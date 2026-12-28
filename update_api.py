"""Explicitly approved Git update bridge for the loopback-only UI."""
import os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def run_update(action,sha=None,timeout=45):
 args=[sys.executable,'-I',str(ROOT/'updater.py'),action]
 if sha is not None:
  if not isinstance(sha,str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',sha):
   return {'ok':False,'message':'Invalid candidate SHA.'}
  args+=['--approve',sha]
 env=os.environ.copy()
 env.update(GIT_TERMINAL_PROMPT='0',GIT_CONFIG_NOSYSTEM='1')
 try:
  p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,timeout=timeout,env=env)
  return {'ok':p.returncode==0,'message':(p.stdout+'\n'+p.stderr).strip()[-12000:]}
 except subprocess.TimeoutExpired:
  return {'ok':False,'message':'Update timed out. Check repository status before retrying.'}
 except OSError as e:
  return {'ok':False,'message':str(e)}
def check():
 r=run_update('check')
 m=re.search(r'^Candidate: ([0-9a-f]{40,64})$',r['message'],re.M)
 return {**r,'candidate':m.group(1) if m else None}
def apply(sha):
 return run_update('apply',sha)
