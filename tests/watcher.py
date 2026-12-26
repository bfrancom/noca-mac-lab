import json, pathlib, subprocess, re
s=pathlib.Path('scripts/noca-auto.fish').read_text()
program=s.split('jq -er --arg expected "$id" \'',1)[1].split("'",1)[0]
def test(obj,expected):
 p=subprocess.run(['jq','-er','--arg','expected','test1',program],text=True,input=json.dumps(obj),capture_output=True)
 assert p.stdout==expected,(p.stderr, p.stdout, expected)
 print(obj.get('status','other'),p.returncode,repr(p.stdout[:100]))
test({'status':'planning','steps':[]},'planning\n0\n')
test({'status':'running','steps':[{'status':'completed'}],'used_requests':4},'running\n4\n')
test({'status':'succeeded','used_requests':5,'final':{'conclusion':'OS: Debian 13\nKernel: 6.12.118+deb13-cloud-arm64'}},'succeeded\n5\nOS: Debian 13\nKernel: 6.12.118+deb13-cloud-arm64\n')
test({'status':'failed','final':{'conclusion':'invalid_plan'}},'failed\n0\ninvalid_plan\n')
test({'state':'awaiting_feedback','requests':[{'id':'1','status':'consumed','payload':{}},{'id':'2','status':'pending','payload':{'question':'Approve?', 'approvals':[]}}]},'awaiting_feedback\n0\n{"id":"2","question":"Approve?","approvals":[]}\n')
test({'status':'succeeded','final':{'conclusion':'a\tvalue\n\n$ABC\x1b[0m'}},'succeeded\n0\na\tvalue\n\n$ABC[0m\n')
test({'data':{'state':'completed','final':{'conclusion':'done'}}},'completed\n0\ndone\n')
test({'status':'interrupted','steps':[{'error':'power loss'}]},'interrupted\n0\npower loss\n')
test({'status':'succeeded','task_id':'wrong'},'')
test({'status':'succeeded','final':None},'succeeded\n0\n\n')
test({'error':'not available'},'')
