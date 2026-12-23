import numpy as np
from api.analysis import goal,analyze
from api.main import Request,app
from fastapi.testclient import TestClient
import cv2
def test_goal():
    a=goal([dict(box=[0,0,.2,.2])],[1])
    assert np.isclose(a.sum(),1) and a[:12,:12].sum()>.5

def test_round_trip():
    with TestClient(app) as c:
        assert c.get('/api/report/missing').status_code==404
        assert c.post('/api/analyze',json={}).status_code==422
        r=c.post('/api/analyze',json=dict(urls=['https://example.com','https://example.org'],devices=['Desktop','Tablet','Mobile'],business='Information about example domains',audience='Web developers',objective='Learn more'))
        assert r.status_code==200,r.text[:200]
        data=r.json()
        assert len(data['sites'])==2
        for site in data['sites']:
            assert len(site['views'])==3
            for v in site['views']:
                assert 0<v['score']<=100 and len(set(v['maps']))==3
        assert c.get('/api/report/'+data['token']).json()==data
