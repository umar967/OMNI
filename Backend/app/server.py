"""Local-only API and frontend host. Start from the repository root with start.ps1."""
import base64
from Backend.task_engine import PRESETS, UniversalTask, normalize_task, resolve_task
from Backend.task_library import generate, generate_v1, V1 as LIBRARY_V1
from Backend.task_selection import rank_for_persona
from .schemas import LibraryBrief, InspectionBrief
from Backend.planning import build_cases, update_cases, case_results
from contextvars import copy_context
from . import auth
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
import io
import os
import re
import time
import shutil
from threading import BoundedSemaphore
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from PIL import Image
from pydantic import ValidationError
from Backend.persona_engine.schema import UniversalPersona
from Backend.persona_engine.resolver import compatibility_record, resolve_persona, SKILLS
from Backend.task_outcomes import TaskContract, attach_verification, unverified

from Backend.agents.persona_agent import evaluate_ux
from Backend.agents.providers import PROVIDERS
from . import assistant_turns
from Backend.agents.reasoning import measure, usage, using_provider, provider, run_key, run_context, configured_model, ModelRequestError
from . import storage as db
from .schemas import FeedbackInput, PersonaInput, ProjectInput, PlanInput, PlanUpdate, RunInput, ScreenshotInput, CaptureInput

from Backend import public_browser
EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix='omni-evaluation')
CAPACITY = BoundedSemaphore(3)  # One worker and at most two pending evaluations.
CAPTURES = BoundedSemaphore(1)
Image.MAX_IMAGE_PIXELS = 25_000_000

@asynccontextmanager
async def lifespan(app):
    keys = ["legacy", *(p.name for p in (db.ROOT / "workspaces").glob("*") if p.is_dir())]
    for key in keys:
        token = db.workspace.set(key)
        try:
            for run in db.records("runs"):
                if run["status"] in ("queued", "running"):
                    run.update(status="failed", error="The backend restarted during this evaluation. Start a new run.")
                    db.write(db.safe_file("runs", run["id"]), run)
        finally:
            db.workspace.reset(token)
    if MCP_ENABLED:
        async with mcp.session_manager.run():
            yield
    else:
        yield


MCP_ENABLED = os.getenv('OMNI_MCP_LOCAL') == '1'
app = FastAPI(title='OMNI local API', lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1500, compresslevel=4)
from . import survey
app.include_router(auth.router)
app.include_router(survey.router)


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    return JSONResponse({"detail":"Account database unavailable. Start Docker and run python -m Backend.database."}, status_code=503)


@app.middleware('http')
async def local_access(request: Request, call_next):
    # No remote deployment, authentication substitute, or public listener is intended.
    host = (request.headers.get('host') or '').split(':')[0]
    if host not in ('localhost','127.0.0.1','testserver'):
        return JSONResponse({'detail':'OMNI is a local-only application.'}, status_code=403)
    protocol = MCP_ENABLED and request.url.path in ('/mcp','/token','/authorize','/revoke')
    if protocol:
        if request.headers.get('host') != MCP_BASE.removeprefix('http://') or request.headers.get('origin', MCP_BASE) != MCP_BASE:
            return JSONResponse({'error':'invalid_request'},status_code=403)
        if request.method == 'POST':
            length = request.headers.get('content-length','')
            if not length.isdigit() or len(length)>6 or int(length)>65536:
                return JSONResponse({'error':'invalid_request'},status_code=413)
            if request.url.path == '/token':
                from urllib.parse import parse_qs
                fields = parse_qs((await request.body()).decode('ascii','replace'),keep_blank_values=True)
                if fields.get('resource') != [MCP_BASE+'/mcp'] or any(len(v)!=1 for v in fields.values()):
                    return JSONResponse({'error':'invalid_target'},status_code=400)
    elif request.method in ('POST','PUT','PATCH','DELETE'):
        origin = request.headers.get('origin')
        if request.headers.get('x-omni-client') != 'workspace' or (origin and urlsplit(origin).netloc != request.headers.get('host')):
            return JSONResponse({'detail':'Use the local OMNI workspace to make changes.'}, status_code=403)
    path = request.url.path
    scope = None
    if path.startswith("/api/") and path not in {"/api/health","/api/auth/session","/api/auth/login",
                                                "/api/auth/signup","/api/auth/logout"}:
        user = auth.identify(request)
        if not user:
            return JSONResponse({"detail":"Sign in to continue."}, status_code=401)
        if (user["role"] == "admin") != path.startswith("/api/admin/"):
            return JSONResponse({"detail":"This page is unavailable for your role."}, status_code=403)
        if user["role"] == "engineer":
            if public_browser.enabled() and request.method in ('POST','PUT') and not path.endswith('/stop'):
                if shutil.disk_usage(db.ROOT).free < 2 * 1024**3:
                    return JSONResponse({"detail":"Pilot storage is low. Contact the administrator."}, status_code=507)
            request.state.engineer = user
            scope = db.workspace.set(user["workspace"])
    try:
        response = await call_next(request)
    finally:
        if scope is not None:
            db.workspace.reset(scope)
    if MCP_ENABLED:
        response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Cache-Control'] = 'private, no-cache' if path.startswith('/src/') else 'no-store'
    return response

def get_record(folder, item_id):
    try:
        path = db.safe_file(folder,item_id)
    except ValueError:
        raise HTTPException(400, 'Invalid item identifier.')
    if folder=='personas':
        person=db.persona(item_id)
        if person is None:
            raise HTTPException(404,'Persona not found.')
        return person
    if not path.exists():
        raise HTTPException(404, 'This item was not found.')
    return dict(db.read(path), id=item_id)

def screenshot_path(item_id):
    if '/' in item_id or '\\' in item_id or item_id.startswith('.'):
        raise HTTPException(400, 'Invalid screenshot identifier.')
    path = db.directory('screenshots') / item_id
    if path.suffix.lower() not in ('.png','.jpg','.jpeg') or not path.is_file():
        raise HTTPException(404, 'Screenshot not found.')
    return path

def managed_ai():
    return os.getenv('OMNI_MANAGED_AI') == '1'


def pilot_key():
    if os.getenv('OMNI_FREE_TIER_CONFIRMED') == '1':
        try:
            key = Path(os.getenv('OMNI_PILOT_KEY_FILE', '/run/secrets/omni_gemini')).read_text(encoding='ascii').strip()
            if key and not any(c.isspace() for c in key):
                return key
        except (OSError, UnicodeError):
            pass
    raise HTTPException(503, 'Pilot AI is temporarily unavailable. Please try again later.')


@app.get('/api/health')
def health():
    return {'status':'ok','managed_ai':managed_ai(), 'gemini_configured':False, 'provider':provider().name, 'model':configured_model(), 'capabilities':{'screenshot_ux':True,'saved_explorations':True,'qa':False,'browser_journeys':True,'pause':False}, 'target_url':'http://127.0.0.1:5173/'}

@app.get('/api/pilot/origin')
def pilot_origin():
    """Tell signed-in local clients whether browser operations are restricted."""
    url = urlsplit(os.getenv('OMNI_PILOT_ORIGIN',''))
    if url.scheme in ('http','https') and url.hostname and url.username is None:
        return {'origin':f'{url.scheme}://{url.netloc}'}
    return {'origin':None}


@app.get('/api/personas')
def list_personas():
    return db.personas()

@app.get('/api/personas/schema')
def persona_schema():
    """The future builder uses this schema, including nested defaults and enums."""
    return UniversalPersona.model_json_schema()

@app.post('/api/personas/validate')
def validate_persona(body:UniversalPersona | PersonaInput):
    item = persona_record(body, None)
    return resolve_persona(item).model_dump()

@app.get('/api/personas/form-spec')
def persona_form_spec():
    from Backend.persona_engine.form_metadata import form_specification
    return form_specification()

def persona_record(body, item_id, existing=None):
    try:
        if isinstance(body, UniversalPersona):
            return compatibility_record(body.model_dump(), item_id)
        fields = body.model_dump()
        if existing:
            canonical = resolve_persona(existing).persona.model_dump()
            canonical['profile'].update(name=fields['name'],
                technical_experience=SKILLS.get(fields['technical_skill'], fields['technical_skill']))
            canonical['profile']['task_context'].update(default_goal=fields['goal'], criteria=fields['criteria'])
            return compatibility_record({**existing, **fields, 'universal_persona': canonical}, item_id)
        return compatibility_record(fields, item_id)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(422, str(exc))

@app.post('/api/personas', status_code=201)
def create_persona(body:UniversalPersona | PersonaInput):
    item = persona_record(body, db.identifier())
    db.write(db.safe_file('personas',item['id']),item)
    return item

@app.put('/api/personas/{item_id}')
def update_persona(item_id:str, body:UniversalPersona | PersonaInput):
    existing = get_record('personas',item_id)
    item = persona_record(body, item_id, existing)
    db.save_persona(item_id,item)
    return item

@app.get('/api/projects')
def list_projects():
    return db.records('projects')

@app.post('/api/projects', status_code=201)
def create_project(body:ProjectInput):
    if not body.name.strip():
        raise HTTPException(400,'Add a project name.')
    item = dict(body.model_dump(), id=db.identifier(), created_at=db.now())
    db.write(db.safe_file('projects',item['id']),item)
    return item

@app.get('/api/screenshots')
def list_screenshots():
    result = []
    for path in sorted(db.directory('screenshots').iterdir()):
        if path.suffix.lower() not in ('.png','.jpg','.jpeg'):
            continue
        try:
            meta = db.safe_file('screenshot_meta',path.stem)
            data = db.read(meta) if meta.exists() else {}
        except ValueError:
            data = {}
        result.append(dict(data,id=path.name,name=data.get('name',path.stem.replace('_',' ')),url=f'/api/screenshots/{path.name}',bytes=path.stat().st_size))
    return result

@app.get('/api/screenshots/{item_id}')
def screenshot(item_id:str):
    return FileResponse(screenshot_path(item_id))

def save_image(image_bytes, name='Screenshot', source_url=None):
    if len(image_bytes)>10*1024*1024:
        raise HTTPException(413,'Use an image smaller than 10 MB.')
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            if image.format not in ('PNG','JPEG'):
                raise ValueError('Unsupported format')
            image.load()
            clean = io.BytesIO()
            image.convert('RGB').save(clean,format='PNG')
    except Exception:
        raise HTTPException(400,'Upload a valid PNG or JPEG, up to 25 million pixels.')
    item_id = db.identifier()+'.png'
    (db.directory('screenshots')/item_id).write_bytes(clean.getvalue())
    meta = {'name':name,'source_url':source_url,'created_at':db.now()}
    db.write(db.safe_file('screenshot_meta',Path(item_id).stem),meta)
    return dict(meta,id=item_id,url=f'/api/screenshots/{item_id}')

@app.post('/api/screenshots',status_code=201)
def upload_screenshot(body:ScreenshotInput):
    try:
        image = base64.b64decode(body.data.split(',')[-1], validate=True)
    except Exception:
        raise HTTPException(400,'Invalid image data.')
    return save_image(image,name=body.name)

@app.post('/api/capture',status_code=201)
def capture(body:CaptureInput):
    # A screenshot capture only: no interactions or QA assertions are fabricated.
    from playwright.sync_api import sync_playwright
    if os.getenv('OMNI_CONTAINER_PILOT') == '1':
        raise HTTPException(403,'Local TestLab capture requires the desktop server. Upload a screenshot instead.')
    check_pilot_origin('live', body.url)
    if not CAPTURES.acquire(blocking=False):
        raise HTTPException(429,'A screenshot capture is already running. Try again shortly.')
    try:
        with sync_playwright() as p:
            from Backend.capabilities import browser_options
            with p.chromium.launch(**browser_options(headless=False)) as browser:
                page = browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1,
                                        service_workers='block',accept_downloads=False)
                # Restrict every browser request, including redirects and subresources.
                def guard(route):
                    u = urlsplit(route.request.url)
                    if u.scheme in ('data','blob') or (u.hostname in ('127.0.0.1','localhost') and u.port==5173):
                        route.continue_()
                    else:
                        route.abort()
                page.route('**/*',guard)
                page.goto(body.url,wait_until='networkidle',timeout=30000)
                image = page.screenshot(full_page=True,animations='disabled')
        return save_image(image,name=body.name,source_url=body.url)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502,'Chrome capture failed. Start TestLab on 127.0.0.1:5173 and install Google Chrome, or upload a screenshot instead.')
    finally:
        CAPTURES.release()

def check_pilot_origin(method, url):
    allowed = os.getenv('OMNI_PILOT_ORIGIN')
    if os.getenv('OMNI_CONTAINER_PILOT') == '1':
        if method == 'mobile':
            raise HTTPException(403,'USB testing requires the local dashboard.')
        if method == 'live' and public_browser.enabled():
            try:
                site = public_browser.origin(url)
                public_browser.resolve(*site[1:])
            except ValueError as exc:
                raise HTTPException(403, public_browser.INVALID) from exc
        elif method == 'live' and not allowed:
            raise HTTPException(403,'Configure an authorized staging origin before running a browser.')
    if method == 'live' and allowed:
        from Backend.capabilities import validate_target
        try:
            validate_target(url)
        except ValueError:
            raise HTTPException(403,'This website is outside the configured staging origin.') from None


@app.get('/api/tasks/schema')
def task_schema():
    return UniversalTask.model_json_schema()


@app.get('/api/tasks/presets')
def task_presets():
    return PRESETS


@app.post('/api/tasks/suggest')
def suggest_tasks(body: LibraryBrief):
    library = generate(body.objective, body.method)
    person = get_record('personas', body.persona_id) if body.persona_id else None
    if body.observed_signals is not None:
        # Ephemeral ranking hints only. Never treat client input as inspection evidence.
        from Backend.capabilities import SIGNALS, prioritize
        if not set(body.observed_signals).issubset(SIGNALS):
            raise HTTPException(422, 'Unknown page signal.')
        library = prioritize(library, {'signals': dict.fromkeys(body.observed_signals, 1)})
        library.pop('inspection')
    return rank_for_persona(library, person)


@app.post('/api/tasks/inspect')
async def inspect_tasks(body: InspectionBrief):
    from Backend.capabilities import inspect_site, prioritize
    import asyncio
    await asyncio.to_thread(check_pilot_origin, 'live', body.url)
    person = get_record('personas', body.persona_id) if body.persona_id else None
    try:
        inventory = await inspect_site(body.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from None
    library = generate(body.objective) if body.objective else dict(
        suggestions=[], message='Enter a broad objective to compare task suggestions.')
    return rank_for_persona(prioritize(library, inventory), person)


def resolve_plan(plan):
    from Backend.generated_verification import build
    plan.pop('generated_verification', None)
    try:
        selection = plan.get('library_selection')
        if selection:
            generator = generate_v1 if (plan.get('library_source') or {}).get('version') == LIBRARY_V1 else generate
            library = generator(selection['objective'], plan['method'])
            chosen = next((s for s in library['suggestions'] if s['id'] == selection['id']), None)
            if (not chosen or plan.get('preset_id') or chosen['instructions'] != plan['instructions']
                    or plan.get('preconditions') not in ([], chosen['preconditions'])):
                raise ValueError('Task suggestion changed. Generate it again or use a custom task.')
            plan['preconditions'] = chosen['preconditions']
            plan['library_source'] = {k: library[k] for k in ('version','inventory','domain','sample_size')}
            plan['library_source'].update({k: chosen[k] for k in ('id','pattern','support')})
        task = normalize_task(plan)
        if task.method == 'live' and (not selection or generator is generate):
            spec = build(selection,plan['instructions'],bool(task.contract.endpoint))
            if spec:
                plan['generated_verification'] = spec
        readiness = resolve_task(task, plan['persona'], plan['url'])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    plan['task_definition'] = task.model_dump()
    plan['task_readiness'] = readiness.model_dump()
    return readiness


@app.post('/api/tasks/validate')
def validate_task(body: PlanInput):
    plan = dict(body.model_dump(), persona=get_record('personas', body.persona_id))
    resolve_plan(plan)
    return {key: plan[key] for key in ('task_definition', 'task_readiness')}


@app.post('/api/plans',status_code=201)
def create_plan(body:PlanInput):
    review_only = (body.method == 'live' and os.getenv('OMNI_CONTAINER_PILOT') == '1'
                   and not os.getenv('OMNI_PILOT_ORIGIN') and not public_browser.enabled())
    if not review_only:
        check_pilot_origin(body.method, body.url)
    person = get_record('personas',body.persona_id)
    plan = dict(body.model_dump(), persona=person)
    resolve_plan(plan)
    if body.method == 'mobile' and not body.device_serial:
        raise HTTPException(422, 'Enter the USB serial shown by adb devices.')
    if body.method == 'screenshot':
        if not body.screenshot_id:
            raise HTTPException(400, 'Choose a screenshot.')
        screenshot_path(body.screenshot_id)
    elif urlsplit(body.url).hostname in ('localhost', '127.0.0.1') and urlsplit(body.url).port == 8000:
        raise HTTPException(400, 'Choose the website to test, rather than the OMNI workspace.')
    if body.project_id:
        get_record('projects',body.project_id)
    try:
        cases = build_cases(body.instructions, person, body.method)
        spec = plan.get('generated_verification')
        if spec and spec['mode'] == 'automatic':
            from Backend.objectives import stages
            for i, (_, title, _) in enumerate(stages(body.instructions),1):
                if i > 1 and len(title) <= 500:
                    cases[i-1].update(objective_id=f'objective-{i}', objective_text=title, expected=spec['condition'],
                                      verification='Recorded evidence', evidence=spec['condition'])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    item = dict(plan, id=db.identifier(), created_at=db.now(),
                planner='task_persona_v1', cases=cases)
    if review_only:
        item['review_only'] = True
    db.write(db.safe_file('plans',item['id']),item)
    return item

@app.get('/api/plans/{item_id}')
def get_plan(item_id:str):
    return get_record('plans',item_id)

@app.put('/api/plans/{item_id}')
def update_plan(item_id:str,body:PlanUpdate):
    # Serialize edits with the MCP consent snapshot check and dispatch.
    with db.LOCK:
        item = get_record('plans',item_id)
        try:
            item['cases'] = update_cases(item['cases'], body.cases)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        db.write(db.safe_file('plans',item_id),item)
        return item

@app.get('/api/runs/{item_id}')
def get_run(item_id:str, since:str=''):
    # Run journals are atomically replaced. Skip DB synchronization and plan
    # serialization when a polling client has already seen this file version.
    try:
        path = db.safe_file('runs',item_id)
        stat = path.stat()
    except ValueError:
        raise HTTPException(400,'Invalid item identifier.')
    except FileNotFoundError:
        raise HTTPException(404,'This item was not found.')
    revision = f'{stat.st_mtime_ns:x}-{stat.st_size:x}-{stat.st_ino:x}'
    from .live import previews
    frame = previews.get((db.workspace.get(), item_id))
    if frame:
        from hashlib import sha256
        revision += '-' + sha256(frame.encode()).hexdigest()[:16]
    if since == revision:
        return {'unchanged': True}
    run = dict(get_record('runs',item_id), revision=revision)
    if frame and run['status'] == 'running':
        run['preview'] = frame
    return run

def progress(item_id,message,**changes):
    with db.LOCK:
        run = get_record('runs',item_id)
        run.update(**changes)
        run['logs'].append({'at':db.now(),'message':message})
        db.write(db.safe_file('runs',item_id),run)

def evaluate_run(item_id,plan):
    try:
        if plan.get('method') == 'mobile':
            from Backend.mobile.dashboard import evaluate
            evaluate(item_id, plan, progress)
            return
        if plan.get('method') == 'live':
            from .live import run_live
            progress(item_id,'Opening Chrome for the selected persona.',status='running',stage='preparing')
            from .live import previews
            try:
                run_live(item_id, plan, progress)
            finally:
                previews.pop((db.workspace.get(), item_id), None)
            return
        progress(item_id,'Preparing the selected screenshot and persona.',status='running',stage='preparing')
        path = screenshot_path(plan['screenshot_id'])
        selected = [c for c in plan['cases'] if c['selected']]
        task = plan['instructions']
        progress(item_id,'Preparing screenshot review.',stage='analyzing')
        result = evaluate_ux(plan['persona'],task,path)
        result.update(id=item_id,run_id=item_id,created_at=db.now(),persona_id=plan['persona_id'],persona_snapshot=plan['persona'],task=plan['instructions'],url=plan['url'],mode='UX',project_id=plan['project_id'],screenshot_id=plan['screenshot_id'],cases=selected,model=configured_model(),provider=provider().name,method=f'{provider().name.capitalize()} screenshot UX evaluation')
        contract = TaskContract.model_validate(plan.get('task_contract') or {'description': plan['instructions']})
        attach_verification(result, contract, unverified('Screenshot review does not inspect a live endpoint.', unsupported=contract.endpoint is not None))
        result.update(execution_status='finished', review_status='completed')
        result['task_readiness'] = plan.get('task_readiness')
        result['case_results'] = case_results(selected, {})
        result['model_usage'] = usage()
        db.write(db.safe_file('results',item_id),result)
        progress(item_id,'Findings saved. Report is ready.',status='completed',stage='completed',report_id=item_id)
    except Exception as error:
        # SDK errors may contain sensitive request context: never return their raw text.
        message = str(error) if isinstance(error,ModelRequestError) else 'Evaluation failed. Check your API key, configured model, network and quota, then start a new run.'
        if run_key.get():
            message = message.replace(run_key.get(),'[redacted]')
        progress(item_id,message,status='failed',stage='failed',retryable=isinstance(error, ModelRequestError) and error.retryable,error=message)

def evaluate_with_key(item_id,plan,key,model):
    with measure(), run_context(key, model, lambda message: progress(item_id, message)):
        evaluate_run(item_id,plan)


def run_queued(item_id, plan, key, model, submitted):
    try:
        with db.LOCK:
            run = get_record('runs',item_id)
            if run.get('stop_requested') or time.monotonic() - submitted >= 300:
                reason = 'Cancelled before execution.' if run.get('stop_requested') else 'Queue wait exceeded five minutes. Start a new evaluation.'
                progress(item_id,reason,status='failed',stage='failed',error=reason)
                return
        if public_browser.enabled():
            if not public_browser.slot.acquire(timeout=20):
                reason = 'Browser busy. Try again after the current inspection.'
                progress(item_id,reason,status='failed',stage='failed',error=reason)
                return
            try:
                evaluate_with_key(item_id,plan,key,model)
            finally:
                public_browser.slot.release()
        else:
            evaluate_with_key(item_id,plan,key,model)
    finally:
        if isinstance(provider(), assistant_turns.Assistant):
            provider().close()
        CAPACITY.release()


@app.post('/api/runs/{item_id}/stop')
def stop_run(item_id:str):
    with db.LOCK:
        run = get_record('runs',item_id)
        if run['status'] not in ('queued','running') or run.get('stage') == 'reviewing' or run['plan'].get('method') not in ('live','mobile'):
            raise HTTPException(409,'Only active live sessions can be stopped.')
        assistant_turns.cancel(db.workspace.get(), item_id)
        progress(item_id,'Stop requested. Waiting for the next safe action boundary.',stop_requested=True)
    return {'stop_requested':True}


@app.post('/api/gemini/verify')
def verify_settings(body:dict, request:Request):
    if managed_ai():
        raise HTTPException(403, 'Personal API keys are disabled during the pilot.')
    key = (request.headers.get('x-omni-gemini-key') or '').strip()
    if not key:
        raise HTTPException(400, 'Enter your Gemini API key in Settings.')
    model = body.get('model')
    if not isinstance(model, str) or not provider().valid_model(model) or model == key:
        raise HTTPException(400, 'Choose a valid Gemini model ID.')
    try:
        provider().verify_access(key, model)
    except ModelRequestError as exc:
        raise HTTPException(400, str(exc)) from None
    return {'verified':True}


@app.post('/api/runs',status_code=202)
def create_run(body:RunInput, request:Request):
    with using_provider(PROVIDERS[body.provider]):
        return enqueue_run(body, request)


def start_assistant(plan_id, request, channel, expected=None):
    if os.getenv("OMNI_CONTAINER_PILOT") == "1" or not os.getenv("OMNI_PILOT_ORIGIN"):
        raise HTTPException(403, "Local staging only.")
    with db.LOCK, using_provider(channel):
        plan = get_record("plans", plan_id)
        if plan["method"] != "live" or (expected is not None and expected != plan):
            raise HTTPException(409, "Plan changed. Approve again.")
        return enqueue_run(RunInput(plan_id=plan_id, authorized=True), request)


@app.post("/api/assistant/start")
def start_local_assistant(body: dict, request: Request):
    session = request.cookies.get(auth.COOKIE)
    def active():
        with auth.lock:
            row = auth.sessions.get(session)
            return row and row[1] > time.monotonic()
    if not active() or not isinstance(body.get("plan"), dict):
        raise HTTPException(403, "Active session and approved plan required.")
    plan = body["plan"]
    run = start_assistant(plan["id"], request, assistant_turns.Assistant(("local",session), active), plan)
    return {"id":run["id"], "status":run["status"], "stage":run["stage"]}


@app.post("/api/assistant/{run_id}/turn")
def local_turn(run_id: str, body: dict, request: Request):
    channel = assistant_turns.find(db.workspace.get(),run_id,("local",request.cookies.get(auth.COOKIE)))
    if not body:
        return {"turn":channel.read()}
    if type(body.get("number")) is not int or not isinstance(body.get("reply"),dict):
        raise HTTPException(422, "Supply turn number and JSON reply.")
    return channel.submit(body["number"],body["reply"])


def enqueue_run(body, request):
    plan = get_record('plans',body.plan_id)
    if plan.get('review_only'):
        raise HTTPException(403, 'Review-only plan. Prepare a new plan on an authorized runner.')
    if public_browser.enabled() and (plan.get('method') != 'live' or not body.authorized):
        raise HTTPException(403, 'Confirm authorization for this website before starting.')
    check_pilot_origin(plan.get('method'),plan['url'])
    readiness = resolve_plan(plan)
    if readiness.status == 'blocked':
        raise HTTPException(422, ' '.join(readiness.reasons))
    plan['technical_analysis'] = body.technical_analysis and plan.get('method') == 'live'
    if not any(c['selected'] for c in plan['cases']):
        raise HTTPException(400,'Select at least one review case.')
    assistant = isinstance(provider(), assistant_turns.Assistant)
    if assistant:
        model, key = provider().model(), None
    elif managed_ai():
        if (body.provider != 'gemini' or body.model is not None or
                any(h.startswith('x-omni-') and h.endswith('-key') for h in request.headers)):
            raise HTTPException(400, 'Pilot AI is managed by OMNI. Refresh the page and retry.')
        key, model = pilot_key(), configured_model()
    else:
        if plan['method'] not in ('live','mobile') and not getattr(provider(), 'vision', True):
            raise HTTPException(400, 'This provider does not support screenshot evaluations.')
        key = (request.headers.get(f'x-omni-{body.provider}-key') or '').strip()
        if not key:
            raise HTTPException(400, f'Configure your {body.provider.capitalize()} API key in Settings before starting an evaluation.')
        model = configured_model() if body.model is None else body.model
        if not provider().valid_model(model) or key == model:
            raise HTTPException(400, f'Choose a valid {body.provider.capitalize()} model ID.')
    with db.LOCK:
        runs = db.records('runs')
        if public_browser.enabled() and sum(str(r.get('created_at',''))[:10] == db.now()[:10] for r in runs) >= 10:
            raise HTTPException(429,'Daily pilot limit of 10 evaluations reached. Try again after midnight UTC.')
        if any(r['status'] in ('queued','running') for r in runs):
            raise HTTPException(409,'An evaluation is already running. Wait for it to finish.')
        item = {'id':db.identifier(),'provider':provider().name,'model':model,'status':'queued','stage':'queued','plan':plan,'created_at':db.now(),'logs':[{'at':db.now(),'message':'Evaluation queued.'}],'report_id':None,'error':None}
        if not CAPACITY.acquire(blocking=False):
            raise HTTPException(429,'The evaluation queue is full. Please try again shortly.')
        try:
            db.write(db.safe_file('runs',item['id']),item)
            if assistant:
                provider().bind(db.workspace.get(), item['id'])
            EXECUTOR.submit(copy_context().run,run_queued,item['id'],plan,key,model,time.monotonic())
        except Exception:
            if assistant:
                provider().close()
            CAPACITY.release()
            if db.safe_file('runs',item['id']).exists():
                progress(item['id'],'Could not queue evaluation.',status='failed',stage='failed',error='Queue unavailable.')
            raise HTTPException(503,'Evaluation queue unavailable.') from None
    return item

@app.get('/api/reports')
def list_reports(compact:bool=False):
    return db.report_index() if compact else db.reports()

@app.get('/api/reports/{item_id}')
def get_report(item_id:str):
    report=next(iter(db.reports(only=item_id)),None)
    if report is None:
        raise HTTPException(404,'Report not found.')
    path = db.safe_file('engineer_feedback',item_id)
    return dict(report,engineer_feedback=db.read(path) if path.exists() else [])

@app.post('/api/reports/{item_id}/feedback',status_code=201)
def add_feedback(item_id:str,body:FeedbackInput):
    with db.LOCK:
        report = get_report(item_id)
        index = body.finding_index
        if body.disposition in ('accepted','rejected','duplicate','incorrect') and index is None:
            raise HTTPException(422,'Choose the finding you reviewed.')
        if index is not None and index >= len(report.get('findings',[])):
            raise HTTPException(422,'Finding is unavailable.')
        if body.disposition in ('missed','comment') and not body.comment.strip():
            raise HTTPException(422,'Describe the missed issue or add a comment.')
        entry = dict(body.model_dump(), id=db.identifier(),created_at=db.now(),
                     finding=report['findings'][index].get('issue') if index is not None else None)
        db.write(db.safe_file('engineer_feedback',item_id),report['engineer_feedback']+[entry])
    return entry


@app.get('/api/reports/{item_id}/evidence')
def get_report_evidence(item_id:str):
    if item_id not in db.report_sources():
        raise HTTPException(404,'Report not found.')
    return db.report_evidence(item_id)

@app.get('/api/reports/{item_id}/evidence/{filename}')
def get_evidence_image(item_id:str, filename:str):
    source = db.report_sources().get(item_id)
    if not source or source.name != 'report.json' or not re.fullmatch(r'step-[1-9][0-9]*-(before|after)\.png', filename):
        raise HTTPException(404, 'Screenshot not found.')
    path = source.parent / 'evidence' / filename
    if not path.is_file() or path.resolve().parent != (source.parent / 'evidence').resolve():
        raise HTTPException(404, 'Screenshot not found.')
    return FileResponse(path, media_type='image/png')

FRONTEND = Path(__file__).resolve().parents[2] / 'Frontend'
if MCP_ENABLED:
    from . import mcp_service
    if os.getenv('OMNI_CONTAINER_PILOT') == '1':
        raise RuntimeError('Local MCP development mode is disabled in hosted deployments.')
    MCP_BASE = 'http://127.0.0.1:' + str(int(os.getenv('OMNI_MCP_PORT','8000')))
    mcp, transport = mcp_service.install(app, MCP_BASE, 'http://127.0.0.1:8766/callback')
    transport.mount('/',StaticFiles(directory=FRONTEND,html=True),name='frontend')
    app.mount('/',transport)
else:
    app.mount('/',StaticFiles(directory=FRONTEND,html=True),name='frontend')
