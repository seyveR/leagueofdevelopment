"""Cognitive task observations separated from activity matching; history is immutable."""
from copy import deepcopy
from uuid import uuid5, NAMESPACE_URL
from random import Random
from .discovery_v21 import SETS as PREVIOUS
from .journey_content import DIRECTIONS, items
from .journey_assessment import score_task

VERSION = 'discovery-2.2.0'
COGNITIVE = {'attention':'Внимание', 'memory':'Память', 'thinking':'Мышление', 'planning':'Планирование'}
# Editorial activity-matching rules, not psychometric norms or sport aptitude.
WEIGHTS = {
    'technical': {'thinking': .6, 'planning': .4},
    'natural': {'attention': .5, 'thinking': .5},
    'art': {'attention': .5, 'memory': .5},
    'social': {'memory': .5, 'planning': .5},
    'sport': {'attention': .5, 'planning': .5},
}
CONTEXT = {
    'technical':'задачи с алгоритмами и планом проекта',
    'natural':'наблюдения, сравнение и поиск закономерностей',
    'art':'работа с образами, деталями и композицией',
    'social':'запоминание информации и подготовка совместных действий',
    'sport':'следование правилам и плану действий в подвижных играх',
}

def memory(level, second=False):
    pool=['🍎','🍐','🍋','🍇','🍓','🥕','🚗','🚲','🚀','⛵','🎈','🧸','🎨','🎹','⚽','🏆']
    if second: pool=pool[8:]+pool[:8]
    count=3+level
    pool=pool[:count*2]
    key=[str(i) for i in range(0,count*2,2)]
    choices=items(pool)
    Random(f'memory-{level}-{second}').shuffle(choices)
    return {'mechanic':'memory','category':'memory','prompt':'Запомни картинки и найди их после скрытия.',
            'config':{'choices':choices,'material':[pool[int(i)] for i in key],'key':key,'max_select':count}}

def attention(level, second=False):
    length=8+4*level
    symbols=['🟡','🔵','🟢','🟣'] if second else ['⭐','🌙','☀️','☁️']
    labels=[symbols[(i*3+i//4)%4] for i in range(length)]
    target=symbols[0]
    return {'mechanic':'targets','category':'attention','prompt':f'Найди все {target}. Остальные картинки не выбирай.',
            'config':{'choices':items(labels),'columns':4,'key':[str(i) for i,s in enumerate(labels) if s==target]}}

def make_set(group, spec, level):
    tasks=deepcopy(spec['tasks'])
    replacements={'v2-technical-1':attention(level), 'v2-natural-1':memory(level),
                  'v2-art-1':attention(level,True), 'v2-social-1':memory(level,True)}
    for task in tasks:
        if task['id'] in replacements: task.update(replacements[task['id']])
        else: task['category']='planning' if task['mechanic']=='order' else 'thinking'
        task['prompt']=task['prompt'].replace('приложение X','приложение N').replace('что X вызывает','что N вызывает')
        if group=='4-7':
            if task['id']=='v2-natural-3':task['prompt']='Как растёт дерево? Нажимай карточки в нужном порядке.'
            if task['id']=='v2-art-3':
                for choice in task['config']['choices']:
                    if choice['id']=='0':choice['label']='✂️ Вырезать детали со взрослыми'
            if task['id']=='v2-sport-2':task['prompt']='Как правильно начать занятие на физкультуре?'
    return {**spec,'id':str(uuid5(NAMESPACE_URL,f'liga/discovery/{group}/2.2')),'version':'2.2.0','tasks':tasks}

SETS={group:make_set(group,spec,level) for level,(group,spec) in enumerate(PREVIOUS.items())}

def evaluate(tasks, answers):
    buckets={k:[] for k in COGNITIVE}; details=[]
    for task in tasks:
        value=score_task(task,answers[task['id']])
        if task['mechanic']=='order':value={'correct':int(value['correct']==value['total']),'total':1}
        buckets[task['category']].append(value)
        details.append({'task_id':task['id'],'prompt':task['prompt'],'metric':task['category'],'score':value})
    cognitive={k:{'correct':sum(v['correct'] for v in values),'total':sum(v['total'] for v in values),
                  'percent':round(sum(v['correct']/v['total'] for v in values)/len(values)*100,1),
                  'tasks':len(values),'name':COGNITIVE[k]} for k,values in buckets.items() if values}
    affinities={d:round(sum(cognitive[k]['percent']*w for k,w in weights.items()),1) for d,weights in WEIGHTS.items()}
    ranked=sorted(DIRECTIONS,key=lambda d:(-affinities[d],d))
    main=[d for d in ranked if affinities[d]>=70][:1]
    alternatives=[d for d in ranked if main and d not in main and affinities[d]>=60 and affinities[d]>=affinities[main[0]]-15][:2]
    def item(d):
        sources=', '.join(COGNITIVE[k].lower() for k in WEIGHTS[d])
        return {'code':d,'name':DIRECTIONS[d],'reason':f'В подборе учтены {sources}. В этом направлении — {CONTEXT[d]}.'}
    support=[{'code':k,'name':v['name'],'message':f"Верно выполнено {v['correct']} из {v['total']} действий. Можно потренироваться и повторить задания."}
             for k,v in sorted(cognitive.items(),key=lambda kv:(kv[1]['percent'],kv[0])) if v['percent']<60]
    # Separate practice route: choose activities covering the least successful task skills.
    weakest={s['code'] for s in support[:2]}
    support_codes=sorted((d for d in DIRECTIONS if any(k in weakest for k in WEIGHTS[d])),
                         key=lambda d:(-sum(w for k,w in WEIGHTS[d].items() if k in weakest),d)) if weakest else []
    return {'completed':len(answers),'total':len(tasks),'correct':sum(v['correct'] for v in cognitive.values()),
            'test_name':'Когнитивный маршрут','test_code':'discovery','scored':False,'comment':'',
            'cognitive':cognitive,'task_details':details,'affinities':affinities,'preferences':{},
            'directions':[item(d) for d in main],'alternatives':[item(d) for d in alternatives],'exploratory':[],
            'support':support,'support_directions':[item(d) for d in support_codes],
            'recommended_codes':main+alternatives,'support_codes':support_codes,
            'selection_version':'cognitive-activities-1.0.0'}
