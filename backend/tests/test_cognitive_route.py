from copy import deepcopy
from uuid import uuid4
import pytest
from sqlalchemy import select
from app.discovery_v22 import SETS, evaluate, WEIGHTS, COGNITIVE
from app.discovery_v21 import SETS as OLD_SETS
from app.db import SessionLocal
from app.models import TaskSet,TestSession as JourneySession,Answer,Club
from app.platform_models import ProgramInfo
from app.catalog_2026 import uid,seed
from .conftest import register
from .test_api import create_child

def answers(tasks, good):
    result={}
    for task in tasks:
        key=task['config']['key']
        selected=key if good else [] if task['mechanic'] in ('memory','targets') else list(reversed(key)) if task['mechanic']=='order' else [next(c['id'] for c in task['config']['choices'] if c['id'] not in key)]
        result[task['id']]={'selected':selected}
    return result

@pytest.mark.parametrize('group,count',[('4-7',20),('8-10',30),('11-14',40),('15-17',50)])
def test_observed_cognitive_metrics_thresholds_and_history(group,count):
    tasks=SETS[group]['tasks'];before=deepcopy(OLD_SETS[group])
    assert len(tasks)==count and set(t['category'] for t in tasks)==set(COGNITIVE)
    assert sum(t['mechanic']=='memory' for t in tasks)==2
    assert sum(t['mechanic']=='targets' for t in tasks)==2
    perfect=evaluate(tasks,answers(tasks,True))
    assert set(m['percent'] for m in perfect['cognitive'].values())=={100}
    assert len(perfect['directions'])==1 and len(perfect['alternatives'])==2
    assert not perfect['support_codes']
    low=evaluate(tasks,answers(tasks,False))
    assert not low['recommended_codes'] and low['support_codes']
    assert all(m['percent']==0 for m in low['cognitive'].values())
    assert 'reaction' not in low['cognitive'] and 'performance' not in low
    assert OLD_SETS[group]==before and OLD_SETS[group]['id']!=SETS[group]['id']
    assert all(abs(sum(w.values())-1)<.00001 for w in WEIGHTS.values())

def test_agreed_copy_and_immutable_saved_v21_completion(client):
    register(client);child=create_child(client,5)
    tasks=SETS['4-7']['tasks']
    assert 'Как растёт дерево' in tasks[6]['prompt']
    assert 'со взрослыми' in next(c['label'] for c in tasks[10]['config']['choices'] if c['id']=='0')
    assert tasks[17]['prompt']=='Как правильно начать занятие на физкультуре?'
    assert not any('приложение X' in t['prompt'] for s in SETS.values() for t in s['tasks'])
    old=OLD_SETS['4-7'];id=str(uuid4())
    with SessionLocal() as db:
        assert db.get(TaskSet,old['id']).tasks==old['tasks']
        db.add(JourneySession(id=id,child_id=child['id'],task_set_id=old['id'],algorithm_version='discovery-2.1.0',child_snapshot={'name':child['name'],'age':5,'city':child['city']},position=20))
        db.flush()
        for task in old['tasks']:db.add(Answer(session_id=id,task_id=task['id'],option_id='interactive',payload={'selected':task['config']['key']}))
        db.commit()
    r=client.post('/api/sessions/'+id+'/complete');assert r.status_code==200,r.text
    assert 'performance' in r.json()['scores'] and 'cognitive' not in r.json()['scores']
    assert client.post('/api/sessions/'+id+'/complete').json()==r.json()
    assert client.get('/api/market/recommendations/'+id+'?purpose=support').status_code==409

def test_district_filter_name_and_seed_preserve_partner_changes(client):
    register(client)
    for district in ('Октябрьский','Ломоносовский'):
        r=client.get('/api/market/programs',params={'district':district,'city':'Архангельск','age':5})
        assert r.status_code==200 and r.json()
        assert all(p['details']['district']==district for p in r.json())
    assert client.get('/api/market/programs?district=Неизвестный').json()==[]
    assert client.get('/api/market/programs',params={'district':'x'*81}).status_code==422
    p=client.get('/api/market/programs/'+uid('program/art')).json()
    assert p['name']=='Школа творческого развития «Пчёлка»'
    with SessionLocal() as db:
        db.get(Club,p['id']).name='Название организации после редактирования'
        db.get(ProgramInfo,p['id']).district='Другой округ';db.commit();seed(db);db.commit()
        assert db.get(Club,p['id']).name=='Название организации после редактирования'
        assert db.get(ProgramInfo,p['id']).district=='Другой округ'
        db.get(Club,p['id']).name=p['name']
        db.get(ProgramInfo,p['id']).district=p['details']['district'];db.commit()
