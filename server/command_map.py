"""Synthetic site geometry and scenario flight-path fixtures, not surveyed geography."""
SITE = {
    'name': 'Industrial perimeter',
    'bounds': {'south': 19.9998, 'north': 20.0012, 'west': 84.99965, 'east': 85.00235},
    'zones': [
        {'name': 'Main gate', 'south': 20.0, 'north': 20.001, 'west': 85.0, 'east': 85.001},
        {'name': 'Loading yard', 'south': 20.0, 'north': 20.001, 'west': 85.001, 'east': 85.002},
    ],
    'synthetic': True,
}
# Local offsets in degrees * .001, (east, north). Explicit per-frame camera poses.
ROUTES = {
    'routine': [(0.12,.25),(.35,.2),(.7,.24),(1.45,.25),(1.5,.58),(.45,.58),(.3,.36),(.1,.28)],
    'loiter': [(.13,.25),(.23,.34),(.38,.39),(.52,.53),(.6,.61),(.48,.68),(.28,.59),(.23,.42)],
    'escalation': [(.1,.25),(.25,.27),(.42,.28),(.58,.32),(.72,.45),(.75,.62),(.65,.76),(.48,.8),(.31,.72),(.2,.59),(.16,.44),(.3,.39),(.42,.48)],
    'breach': [(.22,.75),(.65,.85),(1.1,.91),(1.55,.95),(1.78,.9),(1.88,.65),(1.55,.65),(1.05,.76)],
    'hazard': [(1.05,.15),(1.3,.28),(1.66,.35),(1.78,.52),(1.69,.69),(1.46,.77),(1.23,.62),(1.13,.4)],
    'vehicle': [(.15,.12),(.31,.15),(.46,.2),(.63,.25),(.78,.3),(.68,.48),(.45,.52),(.23,.38)],
    'gate': [(.05,.55),(.24,.5),(.46,.45),(.58,.31),(.48,.19),(.33,.16),(.18,.28),(.12,.44)],
    'fault': [(.28,.4),(.65,.58),(1.02,.74),(1.45,.8),(1.72,.72),(1.52,.55),(1.16,.42),(.6,.34)],
    'wind': [(.18,.7),(.45,.88),(.88,.9),(1.33,.88),(1.75,.78),(1.8,.52),(1.45,.42),(1.1,.32)],
    'outage': [(.1,.48),(.35,.53),(.65,.56),(.94,.58),(1.22,.61),(1.47,.62),(1.72,.48),(1.9,.29)],
    'daytime': [(.12,.8),(.28,.75),(.41,.66),(.63,.61),(.8,.5),(.74,.31),(.56,.24),(.32,.32)],
}
MATRIX = ['routine','loiter','breach','hazard','vehicle','gate','fault','outage']
DESCRIPTIONS = {
    'all': 'Eight distinct route segments; delivery, threats, safety and delayed telemetry.',
    'routine': 'Gate entries, loading-yard transit and a second scheduled gate entry.',
    'loiter': 'Gate-area observation loop during the simulated after-hours period.',
    'escalation': 'Extended gate observation loop, with dwell escalation over simulated time.',
    'breach': 'North-side perimeter observation, crossing into the loading yard.',
    'hazard': 'Loading-yard observation loop around the simulated smoke evidence.',
    'vehicle': 'South-side gate approach for an unscheduled vehicle.',
    'gate': 'Gate-side loop during the simulated open-gate event.',
    'fault': 'Cross-site route with a battery and wind safety exception; replay is not a flight.',
    'wind': 'Northern cross-site route with sustained high wind.',
    'outage': 'Cross-site pass with three withheld telemetry samples.',
    'daytime': 'Daytime gate observation, negative control for after-hours dwell.',
}
def coordinates(name, n):
    x,y = ROUTES[name][n]
    return round(20+y*.001, 7),round(85+x*.001, 7)

def site_zone(p):
    return next((z['name'] for z in SITE['zones']
                 if z['south']<=p.latitude<z['north'] and z['west']<=p.longitude<z['east']),
                'Outside mapped site')


TITLES = {
    'all': 'Complete threat matrix', 'routine': 'Routine deliveries',
    'loiter': 'After-hours dwell', 'escalation': 'Dwell escalation',
    'breach': 'Perimeter breach', 'hazard': 'Smoke hazard',
    'vehicle': 'Unscheduled vehicle', 'gate': 'Open gate',
    'fault': 'Low battery and wind', 'wind': 'Sustained high wind',
    'outage': 'Delayed telemetry', 'daytime': 'Daytime control',
}

def legs(scenario):
    return MATRIX if scenario == 'all' else [scenario]

def catalog():
    scenarios = {}
    for name,title in TITLES.items():
        points, sections = [], []
        for segment in legs(name):
            sections.append({'id':segment, 'start':len(points), 'count':len(ROUTES[segment])})
            for n in range(len(ROUTES[segment])):
                lat,lon = coordinates(segment,n)
                points.append({'latitude':lat,'longitude':lon,'segment':segment})
        scenarios[name] = {'title':title,'description':DESCRIPTIONS[name],
                           'points':points, 'sections':sections}
    return {'site':SITE, 'scenarios':scenarios}
