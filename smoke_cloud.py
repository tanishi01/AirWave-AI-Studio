from fastapi.testclient import TestClient
from cloud import app
c=TestClient(app)
for path in ['/', '/api/status','/api/scales','/api/presets','/api/exercises','/api/progressions','/hand.task','/browser.js']:
    assert c.get(path).status_code==200,path
print(c.post('/api/visionlab/evaluate').json()['total_benchmark_samples'])
with c.websocket_connect('/ws/stream',headers={'origin':'http://testserver'}) as ws:
    ws.send_json({'action':'motion','hand':[{'x':i*.01,'y':i*.03,'z':0} for i in range(21)]})
    print(ws.receive_json()['gesture'])
for fmt in ['wav','midi']:
    r=c.post('/api/export/'+fmt,json=[dict(timestamp=0,type='note_on'),dict(timestamp=.25,type='note_off')])
    print(fmt,r.status_code,r.content[:4])
    assert r.content[:4] in (b'RIFF',b'MThd')
