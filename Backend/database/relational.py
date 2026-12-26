"""Typed SQL projections of OMNI records. Only internal constants form SQL identifiers."""
from hashlib import sha256
import json
from pathlib import Path
from sqlalchemy import text

TABLES = {"projects":"projects", "personas":"personas", "screenshot_meta":"screenshots",
          "plans":"test_plans", "runs":"evaluation_runs", "results":"reports",
          "persona_snapshots":"persona_snapshots", "engineer_feedback":"feedback"}
CHILDREN = {
    "test_cases": ("case_id","title","expected","selected"),
    "findings": ("issue","severity","category","recommendation"),
    "task_objectives": ("objective_id","expected","status","verification_status","actual"),
    "feedback": ("feedback_id","disposition","comment","severity","finding_index"),
    "interactions": ("action","target_label","action_status","dispatch_state","result"),
}


def identity(key):
    path = Path(key)
    workspace = path.parts[1] if path.parts[0] == "workspaces" else "legacy"
    item = path.parent.name if path.parent.name.startswith("exploration_") else path.stem
    return workspace, item


def replace_children(conn, table, workspace, item, rows):
    parent = "plan_id" if table == "test_cases" else "report_id"
    conn.execute(text(f"DELETE FROM {table} WHERE workspace=:w AND {parent}=:id"), dict(w=workspace,id=item))
    fields = CHILDREN[table]
    values = []
    for position, row in enumerate(rows, 1):
        entry = {field:row.get("id" if field.endswith("_id") else field) for field in fields}
        values.append(dict(entry, workspace=workspace, parent=item, position=position))
    if values:
        columns = ", ".join(fields)
        params = ", ".join(":" + name for name in fields)
        conn.execute(text(f"""INSERT INTO {table}(workspace,{parent},position,{columns})
            VALUES (:workspace,:parent,:position,{params})"""), values)


def journal(conn, workspace, item, path, data, previous):
    history = path.parent / "history.json"
    raw = history.read_bytes() if path.name == "report.json" and history.is_file() else b""
    taps = data.get("taps") or []
    digest = sha256(raw or json.dumps(taps).encode()).hexdigest()
    if digest == previous:
        return digest
    rows = json.loads(raw) if raw else []
    events = [dict(row, action=(row.get("decision") or {}).get("action")) for row in rows]
    events.extend(dict(action="tap", target_label=key, dispatch_state="acknowledged") for key in taps)
    replace_children(conn, "interactions", workspace, item, events)
    for step, row in enumerate(rows, 1):
        for phase in ("before","after"):
            state = row.get(phase)
            params = dict(w=workspace, id=item, step=step, phase=phase)
            if state:
                conn.execute(text("""INSERT INTO observations
                    (workspace,report_id,step,phase,page_title,control_count,text_status)
                    VALUES (:w,:id,:step,:phase,:title,:count,:status)"""),
                    dict(params, title=state.get("title"), count=len(state.get("controls") or []),
                         status=(state.get("text_observation") or {}).get("status")))
            filename = (row.get("screenshots") or {}).get(phase)
            if filename and filename == f"step-{row.get('step')}-{phase}.png":
                conn.execute(text("""INSERT INTO evidence(workspace,report_id,step,phase,filename,available)
                    VALUES (:w,:id,:step,:phase,:filename,:available)"""),
                    dict(params,filename=filename,available=(path.parent/"evidence"/filename).is_file()))
    return digest


def project(conn, root, key, group, data, digest, *, refresh=False):
    table = TABLES[group]
    workspace, item = identity(key)
    def reference(parent, value):
        if value:
            return conn.scalar(text(f"SELECT id FROM {parent} WHERE workspace=:w AND id=:id"),
                               dict(w=workspace,id=value))

    if table == "feedback":
        if reference("reports", item):
            replace_children(conn, table, workspace, item, data)
        return
    fields = dict(workspace=workspace, id=item, source_path=key, digest=digest, created_at=data.get("created_at"))
    profile = data.get("profile") or {}
    if table == "projects":
        fields.update(name=data.get("name"), url=data.get("url"), description=data.get("description"))
    elif table in ("personas","persona_snapshots"):
        fields.update(name=profile.get("name") or data.get("name"))
        if table == "personas":
            fields.update(description=profile.get("description") or data.get("description"), schema_version=data.get("schema_version"))
        else:
            fields.update(report_id=reference("reports",item))
    elif table == "screenshots":
        fields.update(name=data.get("name"), source_url=data.get("source_url"))
    elif table == "evaluation_runs":
        fields.update({k:data.get(k) for k in ("status","stage","provider","model")})
        fields.update(plan_id=reference("test_plans",(data.get("plan") or {}).get("id")))
    elif table in ("reports","test_plans"):
        fields.update(url=data.get("url"), persona_id=reference("personas",data.get("persona_id")),
                      project_id=reference("projects",data.get("project_id")))
        if table == "test_plans":
            fields.update(instructions=data.get("instructions"), method=data.get("method"))
        else:
            fields.update({k:data.get(k) for k in ("task","task_outcome","execution_status","review_status")})
            fields.update(run_id=reference("evaluation_runs",data.get("run_id")),
                          kind=data.get("kind") or ("exploration" if key.endswith("/report.json") else "screenshot"))
    columns = ", ".join(fields)
    params = ", ".join(":" + name for name in fields)
    updates = ", ".join(f"{name}=EXCLUDED.{name}" for name in fields if name not in ("workspace","id"))
    conn.execute(text(f"""INSERT INTO {table} ({columns}) VALUES ({params})
        ON CONFLICT (workspace,id) DO UPDATE SET {updates}"""), fields)
    if table == "test_plans":
        replace_children(conn,"test_cases",workspace,item,data.get("cases") or [])
    if table == "reports":
        replace_children(conn,"findings",workspace,item,data.get("findings") or [])
        replace_children(conn,"task_objectives",workspace,item,(data.get("objective_report") or {}).get("objectives") or [])
        conn.execute(text("UPDATE persona_snapshots SET report_id=:id WHERE workspace=:w AND id=:id AND report_id IS NULL"),
                     dict(w=workspace,id=item))
        update_history(conn, root, key, data, refresh=refresh)


def update_history(conn, root, key, data, *, refresh=False):
    workspace, item = identity(key)
    args = dict(w=workspace,id=item)
    previous = conn.scalar(text("SELECT history_digest FROM reports WHERE workspace=:w AND id=:id FOR UPDATE"),args)
    digest = journal(conn,workspace,item,root/key,data,None if refresh else previous)
    if previous != digest:
        conn.execute(text("UPDATE reports SET history_digest=:digest WHERE workspace=:w AND id=:id"),
                     dict(args,digest=digest))

# Keep optional keys and historical identifiers exactly as recorded. Typed fields
# supply the current scalar values, while the document carries provider extensions.
SCALARS = {
    "projects": ("name","url","description"),
    "test_plans": ("instructions","method","url"),
    "evaluation_runs": ("status","stage","provider","model"),
    "reports": ("task","url","task_outcome","execution_status","review_status"),
    "screenshots": ("name","source_url"),
}


def fetch(conn, table, key, digest):
    if table == "feedback":
        return conn.scalar(text("SELECT payload FROM workspace_documents WHERE path=:key AND digest=:digest"),
                           dict(key=key,digest=digest))
    row = conn.execute(text(f"""SELECT r.*, d.payload FROM {table} r
        JOIN workspace_documents d ON d.path=r.source_path AND d.digest=r.digest
        WHERE r.source_path=:key AND r.digest=:digest"""),dict(key=key,digest=digest)).mappings().first()
    if row is None:
        return None
    record = row["payload"]
    for field in SCALARS.get(table, ()):
        if field in record:
            record[field] = row[field]
    return record
