#!/usr/bin/python3
"""Run on VM 201: verify the local DNS-to-dashboard path without Internet."""
import subprocess

CHECK = r'''
from contextlib import closing
import base64,json,os,socket,sqlite3,struct,time,uuid
from urllib.request import Request,urlopen
name='kestrel-ready-'+uuid.uuid4().hex[:12]+'.invalid'
query_id=int.from_bytes(os.urandom(2),'big')
packet=struct.pack('!6H',query_id,0x0100,1,0,0,0)
packet+=b''.join(bytes([len(label)])+label.encode() for label in name.split('.'))
packet+=b'\0'+struct.pack('!2H',1,1)
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.settimeout(4)
    sock.sendto(packet,('10.10.10.1',53))
    response,_=sock.recvfrom(4096)
    assert len(response)>=12 and struct.unpack('!H',response[:2])[0]==query_id
    assert response[2]&0x80 and response[3]&0x0f==3, 'Expected local .invalid NXDOMAIN response'
found=False
for _ in range(12):
    with closing(sqlite3.connect('/state/kestrel.sqlite3')) as db:
        row=db.execute('SELECT e.client_ip,m.sender_ip,m.source FROM dns_events e JOIN dns_event_metadata m USING(event_id) WHERE e.domain=?',(name,)).fetchone()
        if row:
            assert row==('10.10.10.200','10.10.10.1','pfsense-unbound'), row
            assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
            total=db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0]
            found=True
            break
    time.sleep(0.5)
assert found, 'DNS resolved but query logging/delivery did not arrive; retry after boot checks finish'
auth='Basic '+base64.b64encode((os.environ['KESTREL_DASHBOARD_USER']+':'+os.environ['KESTREL_DASHBOARD_PASSWORD']).encode()).decode()
for path in ['/', '/api/recent-classifications']:
    with urlopen(Request('http://127.0.0.1:8000'+path,headers={'Authorization':auth}),timeout=4) as result:
        assert result.status==200
print(json.dumps({'local_dns': 'ok','fresh_syslog_ingestion': 'ok','database': 'ok','authenticated_dashboard': 'ok','stored_events':total}))
if os.environ.get('KESTREL_MODEL_BUNDLE'):
    from scripts.check_classifier_assets import check
    print(json.dumps({'classifier': check('/state/kestrel.sqlite3', verify_integrity=False)}))
'''


def main():
    subprocess.run(['docker','compose','exec','-T','web','python','-'],
                   input=CHECK.encode(),cwd='/opt/kestrel',check=True)


if __name__ == '__main__':
    main()
