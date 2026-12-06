"""Ki Vidios - minimal local backend server (stdlib, 0€)."""
import os, json, threading, uuid, traceback, shutil
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FRONTEND = os.path.join(ROOT, 'frontend')
OUTPUT = os.path.join(ROOT, 'output')
PROJECTS = os.path.join(ROOT, 'projects')
os.makedirs(OUTPUT, exist_ok=True)
os.makedirs(PROJECTS, exist_ok=True)

import sys
sys.path.insert(0, HERE)
from video_engine import generate_ltx_t2v, assemble_vertical, ffprobe, LTX_STATUS, tts_piper, make_srt, available_voices

JOBS = {}

def _job_path(jid):
    return os.path.join(PROJECTS, jid + '.json')

def _save_job(job):
    path = _job_path(job['id'])
    tmp = path + '.tmp'
    with open(tmp,'w',encoding='utf-8') as f: json.dump(job,f,ensure_ascii=False,indent=2)
    os.replace(tmp, path)

def _load_jobs():
    for name in os.listdir(PROJECTS):
        if not name.endswith('.json'): continue
        try:
            job = json.load(open(os.path.join(PROJECTS,name),'r',encoding='utf-8'))
            if job.get('id'): JOBS[job['id']] = job
        except Exception:
            pass

_load_jobs()

def run_job(job):
    job['status'] = 'running'
    job['progress'] = 5
    job['message'] = 'Starte echte KI-Videogenerierung...'
    job['started_at'] = datetime.now().isoformat(timespec='seconds')
    _save_job(job)
    try:
        prompt = job['prompt']
        fmt = job.get('format','9:16')
        duration = int(job.get('duration_sec', 5))
        # Map format to LTX native sizes (real AI motion)
        if fmt == '16:9':
            w,h = 512,320
        elif fmt == '1:1':
            w,h = 512,512
        else:
            w,h = 320,512  # 9:16
        # 1 clip ~2s from LTX; more clips = longer video
        nclips = max(1, min(4, round(duration / 2)))
        clips = []
        for i in range(nclips):
            job['progress'] = 10 + int(60 * (i / max(1,nclips)))
            job['message'] = f'Generiere echten KI-Videoclip {i+1}/{nclips} (LTX)...'
            _save_job(job)
            seed = 40 + i*13 + (abs(hash(prompt + str(job['id']) + str(i))) % 1000)
            res = generate_ltx_t2v(prompt, width=w, height=h, duration=2.0, seed=seed, job=job, retries=2)
            clips.append(res['path'])
            job.setdefault('clips',[]).append({'path':res['path'],'bytes':res['bytes'],'provider':res['provider'],'type':res['type']})
            _save_job(job)

        # Optional audio preparation (TTS) - if dialogue text provided
        audio_path = None
        srt_path = None
        dialogue = (job.get('dialogue') or '').strip()
        voice_id = job.get('voice_id') or 'de_male_thorsten'
        if dialogue:
            job['progress'] = 75
            job['message'] = 'Erzeuge Sprache (Piper, lokal) + Untertitel...'
            _save_job(job)
            voices = available_voices()
            v = voices.get(voice_id) or list(voices.values())[0]
            if v.get('available'):
                audio_path = os.path.join(OUTPUT, f"kividios_{job['id'][:8]}_audio.wav")
                try:
                    tts_piper(dialogue, v['model'], v['config'], audio_path)
                    job['audio'] = os.path.basename(audio_path)
                    # simple SRT: whole dialogue as one block for now (prepared)
                    import wave as _wave, contextlib
                    with contextlib.closing(_wave.open(audio_path,'r')) as wf:
                        frames = wf.getnframes(); rate = wf.getframerate(); dur = frames/float(rate or 16000)
                    srt_path = os.path.join(OUTPUT, f"kividios_{job['id'][:8]}.srt")
                    make_srt([{'start':0.0,'end':max(1.0,dur),'text':dialogue}], srt_path)
                    job['subtitles'] = os.path.basename(srt_path)
                except Exception as e:
                    job.setdefault('warnings',[]).append(f'TTS/Untertitel fehlgeschlagen: {e}')
                    audio_path = None
            else:
                job.setdefault('warnings',[]).append('Ausgewählte Stimme nicht lokal verfügbar.')

        job['progress'] = 82
        job['message'] = 'Füge Clips zusammen (FFmpeg, MP4)...'
        _save_job(job)
        out_name = f"kividios_{job['id'][:8]}.mp4"
        out_path = os.path.join(OUTPUT, out_name)
        if fmt == '16:9': tw,th = 1280,720
        elif fmt == '1:1': tw,th = 1080,1080
        else: tw,th = 1080,1920
        assemble_vertical(clips, audio_path=audio_path, music_path=None, output_mp4=out_path, target_w=tw, target_h=th)
        probe = ffprobe(out_path)
        # basic sanity
        dur = 0
        try: dur = float((probe.get('format') or {}).get('duration') or 0)
        except: pass
        if dur <= 0:
            raise RuntimeError('Export fehlgeschlagen: Video hat keine gültige Dauer.')
        job['output'] = out_name
        job['output_path'] = out_path
        job['probe'] = probe
        job['duration_actual'] = dur
        job['progress'] = 100
        job['status'] = 'done'
        job['message'] = 'Fertig. Echter KI-Videoclip erzeugt (LTX, getestete kostenlose Quelle).'
        job['finished_at'] = datetime.now().isoformat(timespec='seconds')
        _save_job(job)
    except Exception as e:
        job['status'] = 'error'
        job['message'] = str(e)
        job['error_detail'] = traceback.format_exc()[-2000:]
        job['progress'] = 100
        job['finished_at'] = datetime.now().isoformat(timespec='seconds')
        _save_job(job)

def start_job(job):
    job['status'] = 'queued'
    job['progress'] = 0
    job['message'] = 'Wartet...'
    job['clips'] = []
    job.pop('error_detail', None)
    job.pop('output', None)
    job.pop('output_path', None)
    job.pop('probe', None)
    _save_job(job)
    t = threading.Thread(target=run_job, args=(job,), daemon=True)
    t.start()

class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = urlparse(path).path
        if p == '/' or p == '':
            return os.path.join(FRONTEND, 'index.html')
        if p.startswith('/output/'):
            return os.path.join(OUTPUT, p[len('/output/'):])
        if p.startswith('/frontend/'):
            return os.path.join(FRONTEND, p[len('/frontend/'):])
        fp = os.path.join(FRONTEND, p.lstrip('/'))
        if os.path.exists(fp):
            return fp
        return os.path.join(FRONTEND, 'index.html')

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin','*')
        self.send_header('Cache-Control','no-store')
        super().end_headers()

    def _json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin','*')
        self.send_header('Access-Control-Allow-Methods','GET,POST,OPTIONS')
        self.send_header('Access-Control-Allow-Headers','Content-Type')
        self.end_headers()

    def do_GET(self):
        p = urlparse(self.path).path
        if p == '/api/status':
            return self._json(200, {'app':'Ki Vidios','status':'ok','provider':LTX_STATUS, 'voices': available_voices()})
        if p == '/api/jobs':
            jobs = sorted(JOBS.values(), key=lambda x:x.get('created_at',''), reverse=True)
            return self._json(200, {'jobs': jobs})
        if p.startswith('/api/jobs/'):
            jid = p.rsplit('/',1)[-1]
            job = JOBS.get(jid)
            if not job: return self._json(404, {'error':'Job nicht gefunden'})
            return self._json(200, job)
        return super().do_GET()

    def do_POST(self):
        p = urlparse(self.path).path
        length = int(self.headers.get('Content-Length',0))
        body = self.rfile.read(length).decode('utf-8') if length else '{}'
        try:
            data = json.loads(body) if body else {}
        except Exception:
            data = {}

        if p == '/api/generate':
            prompt = (data.get('prompt') or '').strip()
            if not prompt:
                return self._json(400, {'error':'Prompt fehlt'})
            job = {
                'id': uuid.uuid4().hex[:12],
                'created_at': datetime.now().isoformat(timespec='seconds'),
                'prompt': prompt,
                'format': data.get('format','9:16'),
                'duration_sec': int(data.get('duration_sec', 4)),
                'language': data.get('language','de'),
                'dialogue': (data.get('dialogue') or '').strip(),
                'voice_id': data.get('voice_id') or '',
                'status': 'queued',
                'progress': 0,
                'message': 'Wartet...',
                'clips': [],
            }
            JOBS[job['id']] = job
            _save_job(job)
            start_job(job)
            return self._json(200, job)

        if p.startswith('/api/jobs/') and p.endswith('/retry'):
            jid = p.split('/')[-2]
            job = JOBS.get(jid)
            if not job: return self._json(404, {'error':'Job nicht gefunden'})
            # reuse settings
            job['created_at'] = datetime.now().isoformat(timespec='seconds')
            start_job(job)
            return self._json(200, job)

        return self._json(404, {'error':'not found'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT','8787'))
    print(f'Ki Vidios läuft auf http://localhost:{port}')
    print(f'Frontend: {FRONTEND}')
    HTTPServer(('127.0.0.1', port), Handler).serve_forever()
