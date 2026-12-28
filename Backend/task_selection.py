"""Provisional developer-side ordering of existing goals. Never change task content."""
from Backend.persona_engine.resolver import resolve_persona


VERSION = 'persona-selection-1'

# Scenario affordances, not actions the persona must follow.
FAMILIES = {
    'shopping.discover': {'discovery', 'search'},
    'shopping.browse': {'browse', 'discovery'},
    'shopping.details': {'information', 'search'},
    'shopping.compare': {'comparison', 'multi_step'},
    'shopping.cart': {'multi_step'},
    'shopping.filter': {'filter', 'browse', 'multi_step'},
    'shopping.returns': {'terms', 'information'},
    'entertainment.discover': {'discovery', 'search'},
    'entertainment.browse': {'browse', 'discovery'},
    'entertainment.play': {'direct'},
    'entertainment.details': {'information'},
    'entertainment.find-play': {'search', 'multi_step'},
    'entertainment.rating': {'comparison', 'information'},
    'travel.discover': {'search', 'discovery'},
    'travel.browse': {'browse', 'discovery'},
    'travel.compare': {'comparison', 'multi_step'},
    'travel.terms': {'terms', 'information'},
    'travel.select': {'multi_step', 'direct'},
}


def preferences(profile, domain, tags):
    """Ordered rules. An explicit avoidance overrides positive preference matches."""
    nav = profile.navigation
    context = profile.task_context
    if nav.filtering == 'avoid' and 'filter' in tags:
        return (True,), ['This profile prefers to avoid filters.']
    familiar = context.domain.strip().casefold() == domain.casefold()
    rules = [
        (nav.filtering == 'prefer' and 'filter' in tags, 'Matches the preference for filtering.'),
        (nav.strategy == 'search_first' and 'search' in tags, 'Suits a search-first approach.'),
        (nav.strategy == 'browse_first' and 'browse' in tags, 'Suits a browse-first approach.'),
        (profile.recovery.approach == 'cautious' and 'terms' in tags,
         'Lets a cautious visitor check terms before committing.'),
        (familiar and context.domain_familiarity == 'novice' and 'discovery' in tags,
         'Introduces a less familiar domain.'),
        (familiar and context.domain_familiarity == 'experienced' and 'comparison' in tags,
         'Offers a comparison in a familiar domain.'),
        (profile.technical_experience == 'advanced' and 'multi_step' in tags,
         'Exercises a multi-step goal for an advanced profile.'),
        (profile.technical_experience == 'beginner' and 'discovery' in tags,
         'Starts with discovery for a beginner profile.'),
        (profile.website_familiarity == 'frequent' and 'direct' in tags,
         'Offers a direct goal for a frequent visitor.'),
        (profile.website_familiarity == 'first_visit' and 'discovery' in tags,
         'Explores what a first-time visitor can find.'),
    ]
    return (False, *(not match for match, _ in rules)), [why for match, why in rules if match]


def rank_for_persona(library, person):
    if person is None or not library['suggestions']:
        return library
    runtime = resolve_persona(person)
    policy = dict(version=VERSION, status='provisional', name=runtime.persona.profile.name)
    if runtime.unsupported_capabilities:
        return dict(library, selection=dict(policy, supported=False),
                    message='This persona requires unsupported browser capabilities. Choose a compatible persona to run these tasks.')
    ranked = []
    for candidate in library['suggestions']:
        tags = FAMILIES[candidate['id']]
        priority, reasons = preferences(runtime.persona.profile, library['domain'], tags)
        group = candidate.get('evidence', {}).get('status', 'unknown')
        rank = (('observed', 'partial', 'unknown').index(group), priority)
        ranked.append((rank, dict(candidate, persona_reasons=reasons)))
    # Stable tie breaking retains the original Mind2Web ordering.
    ranked.sort(key=lambda row: row[0])
    return dict(library, selection=dict(policy, supported=True),
                suggestions=[candidate for _, candidate in ranked])
