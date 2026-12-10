import pytest
from pydantic import ValidationError
from backend.models import Bundle, Concept, Relationship, Source
from backend.discovery.engine import DiscoveryEngine, RankingConfig


def fixture():
    nodes=[Concept(id=n,title=n,disciplines=[d]) for n,d in [('a','Physics'),('b','Math'),('c','Biology'),('d','Psychology'),('isolated','Theology')]]
    source=Source(id='s',title='Fixture',url='https://example.org',license='CC0',attribution='Test fixture',revision_id='1')
    edges=[]
    for i,(a,b) in enumerate([('a','b'),('b','d'),('a','c'),('c','d'),('b','c')]):
        edges.append(Relationship(id=f'r{i}',source=a,target=b,type='RELATED_TO',justification='Synthetic test route',provenance='editorial',evidence=['s']))
    edges.append(Relationship(id='reject',source='a',target='isolated',type='RELATED_TO',justification='Rejected',provenance='editorial',review_status='rejected'))
    return Bundle(records=[*nodes,source,*edges])


def test_paths_explain_every_step_and_reverse_direction():
    engine=DiscoveryEngine(fixture())
    recommendations=engine.connect('d','a',3)
    assert len(recommendations)==3
    assert len({tuple(r['path']) for r in recommendations})==3
    for rec in recommendations:
        assert rec['path'][0]=='d' and rec['path'][-1]=='a'
        assert len(rec['relationships'])==len(rec['path'])-1
        assert rec['sources'] and rec['explanation'] and rec['review_status']=='candidate'
        assert all(0<=s<=1 for s in rec['signals'].values())
        assert any(e['traversed_reverse'] for e in rec['relationships'])
    assert engine.connect('a','isolated')==[]
    with pytest.raises(KeyError): engine.connect('missing','a')


def test_serendipity_excludes_neighbors_and_disconnected():
    engine=DiscoveryEngine(fixture())
    results=engine.serendipity('a')
    assert [r['target'] for r in results]==['d']
    assert engine.connect('a','a')==[]
    assert results==engine.serendipity('a')


def test_analysis_algorithms_and_config_validation():
    engine=DiscoveryEngine(fixture())
    result=engine.analysis('a')
    assert abs(sum(result['personalized_pagerank'].values())-1)<1e-7
    assert result['similarity']['d']['common_neighbors']==2
    assert result['similarity']['d']['jaccard']==1
    assert result['communities'] and result['betweenness'] and result['cross_disciplinary']
    with pytest.raises(ValidationError): RankingConfig(weights={'semantic_relevance':-1})
    with pytest.raises(ValidationError): RankingConfig(weights={'unknown':1})
    with pytest.raises(ValidationError): RankingConfig(max_hops=100)


def test_discovery_api(tmp_path):
    from fastapi.testclient import TestClient
    from backend.api.app import create_app
    with TestClient(create_app(tmp_path/'a.db')) as client:
        result=client.get('/api/discovery/connect',params={'start':'c:computation','end':'c:consciousness','k':3})
        assert result.status_code==200 and result.json()['recommendations']
        assert client.get('/api/discovery/bridge',params={'origin':'q:existence'}).status_code==200
        assert client.get('/api/discovery/serendipity',params={'origin':'q:existence'}).status_code==200
        assert client.get('/api/discovery/analysis',params={'origin':'missing'}).status_code==404
        assert client.get('/api/discovery/connect',params={'start':'c:computation','end':'c:consciousness','k':101}).status_code==422
