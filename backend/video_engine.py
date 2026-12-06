"""
Ki Vidios - Video Engine (modular)
Real AI video generation via free Hugging Face Spaces (tested: LTX Video Distilled).
TTS via local Piper (tested). Assembly via FFmpeg (tested).
No paid APIs, no keys, no cards.
"""
import os, json, time, re, wave, subprocess, urllib.parse, shutil
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(BASE, 'work')
OUT = os.path.join(BASE, 'output')
PROJECTS = os.path.join(BASE, 'projects')
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
os.makedirs(PROJECTS, exist_ok=True)

LTX_BASE = 'https://lightricks-ltx-video-distilled.hf.space'
LTX_STATUS = {
    'name': 'LTX Video Distilled (Lightricks) via Hugging Face ZeroGPU',
    'cost': '0€ (public Space, no API key used)',
    'tested': True,
    'limits': 'Kostenlose Queue/Quota; kann ausgelastet sein oder Fehler liefern. Keine Garantie.',
    'notes': 'Real AI video generation (T2V). Sichtbare Bewegung getestet. Kurze Clips, kleine native Auflösung.'
}

VOICES = {
    'ar_female_emirati': {
        'label': 'Arabisch (weiblich, Emirati) - getestet',
        'lang': 'ar',
        'model': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'ar-emirati-female.onnx')),
        'config': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'ar-emirati-female.onnx.json')),
    },
    'ar_male_jordan': {
        'label': 'Arabisch (männlich, Jordanisch)',
        'lang': 'ar',
        'model': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'ar_JO-kareem-low', 'ar_JO-kareem-low.onnx')),
        'config': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'ar_JO-kareem-low', 'ar_JO-kareem-low.onnx.json')),
    },
    'de_male_thorsten': {
        'label': 'Deutsch (männlich, Thorsten)',
        'lang': 'de',
        'model': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'de_DE-thorsten-low', 'de_DE-thorsten-low.onnx')),
        'config': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'de_DE-thorsten-low', 'de_DE-thorsten-low.onnx.json')),
    },
    'de_female_kerstin': {
        'label': 'Deutsch (weiblich, Kerstin)',
        'lang': 'de',
        'model': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'de_DE-kerstin-low', 'de_DE-kerstin-low.onnx')),
        'config': os.path.normpath(os.path.join(BASE, '..', 'work', 'models', 'piper', 'de_DE-kerstin-low', 'de_DE-kerstin-low.onnx.json')),
    },
}

def available_voices():
    out = {}
    for k,v in VOICES.items():
        out[k] = {**v, 'available': os.path.exists(v['model'])}
    return out

def _log(job, msg):
    job.setdefault('logs', []).append({'t': datetime.now().isoformat(timespec='seconds'), 'msg': msg})
    job['logs'] = job['logs'][-60:]
    print('[Ki Vidios]', msg)

def ffprobe(path):
    cmd = ['ffprobe','-v','error','-show_entries','format=duration,size,bit_rate,format_name',
           '-show_entries','stream=codec_name,width,height,nb_frames,r_frame_rate,pix_fmt','-of','json',path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0: return {'error': r.stderr[-400:]}
    return json.loads(r.stdout)

def _friendly_error(e):
    s = str(e)
    sl = s.lower()
    if '429' in s or 'quota' in sl or 'rate' in sl:
        return 'Kostenloses Limit/Quota erreicht (Hugging Face Space). Bitte später erneut versuchen.'
    if '503' in s or '502' in s or '504' in s or 'unavailable' in sl:
        return 'Kostenloser Dienst vorübergehend nicht verfügbar (503/502). Bitte erneut versuchen.'
    if 'timeout' in sl or 'timed out' in sl:
        return 'Zeitüberschreitung beim kostenlosen Dienst. Bitte erneut versuchen.'
    if 'no video url' in sl or 'keine video-url' in sl or 'event: error' in sl or 'ltx generation error' in sl:
        return 'Der kostenlose Video-Dienst hat keinen Clip geliefert (Queue/Quota/Fehler). Bitte erneut versuchen.'
    return s

def generate_ltx_t2v(prompt, negative='', width=512, height=320, duration=2.0, seed=42, job=None, retries=2):
    """Generate a real AI video clip via LTX (tested free endpoint). Returns local mp4 path."""
    import requests
    last = None
    for attempt in range(1, retries+2):
        try:
            if job: _log(job, f'LTX T2V Anfrage (Versuch {attempt}): seed={seed} dur={duration}s')
            payload = {'data':[prompt, negative or 'worst quality, blurry, distorted, text, watermark', None, None,
                               int(height), int(width), 'text-to-video', float(duration), 9, int(seed), False, 1.0, True]}
            r = requests.post(LTX_BASE + '/gradio_api/call/text_to_video', json=payload, timeout=90)
            r.raise_for_status()
            eid = r.json().get('event_id')
            if not eid:
                raise RuntimeError('LTX: keine event_id erhalten: ' + r.text[:300])
            r2 = requests.get(LTX_BASE + f'/gradio_api/call/text_to_video/{eid}', stream=True, timeout=(30,300))
            url=None; saw_error=False; err_line=''
            for line in r2.iter_lines(decode_unicode=True):
                if not line: continue
                if line.startswith('event: error'): saw_error=True
                if line.startswith('data:'):
                    m = re.search(r'"url"\s*:\s*"(https?://[^"]+\.mp4[^"]*)"', line)
                    if m: url = m.group(1).replace('\\/', '/')
                    if saw_error and 'error' in line.lower():
                        err_line = line[:400]
            if not url:
                raise RuntimeError('LTX: keine Video-URL erhalten (Queue/Quota/Fehler). ' + err_line)
            if job: _log(job, 'LTX Clip erzeugt, lade herunter...')
            mp4 = requests.get(url, timeout=180).content
            name = f"ltx_{int(time.time())}_{seed}_{attempt}.mp4"
            path = os.path.join(WORK, name)
            with open(path,'wb') as f: f.write(mp4)
            meta = ffprobe(path)
            return {'path': path, 'url': url, 'bytes': len(mp4), 'probe': meta, 'provider': LTX_STATUS['name'], 'type': 'real_ai_video'}
        except Exception as e:
            last = e
            if attempt <= retries:
                wait_s = 3 * attempt
                if job: _log(job, f'Versuch {attempt} fehlgeschlagen: {_friendly_error(e)} – neuer Versuch in {wait_s}s')
                time.sleep(wait_s)
            else:
                break
    raise RuntimeError(_friendly_error(last))

def tts_piper(text, model_path, config_path, out_wav):
    os.makedirs(os.path.dirname(out_wav), exist_ok=True)
    if os.path.exists(out_wav) and os.path.getsize(out_wav) > 1000:
        return out_wav
    from piper_tts import PiperVoice
    try:
        voice = PiperVoice.load(model_path, config_path=config_path if config_path and os.path.exists(config_path) else None)
    except TypeError:
        voice = PiperVoice.load(model_path)
    with wave.open(out_wav, 'wb') as wf:
        voice.synthesize_wav(text, wf)
    return out_wav

def make_srt(lines, out_path):
    def fmt(s):
        h=int(s//3600); m=int((s%3600)//60); sec=s%60
        return f"{h:02d}:{m:02d}:{sec:06.3f}".replace('.',',')
    with open(out_path,'w',encoding='utf-8') as f:
        for i,l in enumerate(lines,1):
            f.write(f"{i}\n{fmt(l['start'])} --> {fmt(l['end'])}\n{l['text']}\n\n")
    return out_path

def assemble_vertical(clips, audio_path, music_path, output_mp4, target_w=1080, target_h=1920, fps=30):
    if not clips:
        raise RuntimeError('Keine Clips zum Zusammenfügen vorhanden')
    list_path = os.path.join(WORK, f'concat_{int(time.time()*1000)}.txt')
    with open(list_path,'w',encoding='utf-8') as f:
        for c in clips:
            p = os.path.abspath(c).replace('\\','/')
            f.write(f"file '{p}'\n")
    tmp = os.path.join(WORK, f'tmp_concat_{int(time.time()*1000)}.mp4')
    cmd = ['ffmpeg','-y','-f','concat','-safe','0','-i',list_path,
           '-vf',f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2:black,fps={fps},format=yuv420p",
           '-c:v','libx264','-preset','ultrafast','-crf','23','-an', tmp]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('FFmpeg concat fehlgeschlagen: ' + r.stderr[-800:])
    cmd2 = ['ffmpeg','-y','-i',tmp]
    if audio_path and os.path.exists(audio_path):
        cmd2 += ['-i', audio_path]
    if music_path and os.path.exists(music_path):
        cmd2 += ['-i', music_path]
    if audio_path and os.path.exists(audio_path) and music_path and os.path.exists(music_path):
        cmd2 += ['-filter_complex','[1:a]volume=1.0[a1];[2:a]volume=0.15,aloop=loop=-1:size=200000000[a2];[a1][a2]amix=inputs=2:duration=first:dropout_transition=2[a]',
                 '-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','160k','-shortest', output_mp4]
    elif audio_path and os.path.exists(audio_path):
        cmd2 += ['-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','160k','-shortest', output_mp4]
    else:
        cmd2 += ['-map','0:v','-c:v','copy', output_mp4]
    r2 = subprocess.run(cmd2, capture_output=True, text=True)
    if r2.returncode != 0:
        shutil.copyfile(tmp, output_mp4)
    for pth in [list_path, tmp]:
        try: os.remove(pth)
        except: pass
    return output_mp4
