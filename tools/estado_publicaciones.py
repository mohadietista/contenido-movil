#!/usr/bin/env python3
"""Estado real de las publicaciones de @mohadietista para la pestaña «Contenido» del Panel.

  python3 estado_publicaciones.py [--metricool RUTA.json] [--sin-notas] [--prueba]

Qué hace (fuente de cada dato, sin duplicar):
  1. YouTube (API, OAuth de solo lectura de yt-analisis): vídeos programados y publicados del canal.
  2. Metricool: lee la respuesta de getScheduledPosts que guarda la tarea «panel-contenido»
     (la herramienta solo existe dentro de Claude). Sin --metricool, conserva lo del último volcado.
  3. Escribe «07 Sistema/Panel/Publicaciones.json» (generado: no se edita a mano; la app lo lee).
  4. Pone al día las notas de vídeo largo y de reel: si YouTube o Metricool dicen que ya está
     programado o publicado, cambia `fase` (solo hacia delante), y rellena `fecha_publicacion` y `url`
     si están vacías. No toca nada más. --sin-notas no escribe en las notas; --prueba no escribe nada.
"""
import datetime, json, os, re, sys, unicodedata, importlib.util

BOVEDA = '/Users/moha/Proyectos/PKM'
SALIDA = os.path.join(BOVEDA, '07 Sistema/Panel/Publicaciones.json')
YT_ANALISIS = os.path.expanduser('~/Proyectos/Herramientas/yt-analisis/canal.py')
CARPETAS = ['04 Proyectos/@mohadietista/YouTube/Vídeos', '04 Proyectos/@mohadietista/Contenido vertical']
ANTES = ['idea', 'validacion', 'investigacion', 'guion', 'por_grabar', 'por_editar', 'montaje', 'programar', 'por_revisar']
ORDEN = {f: i for i, f in enumerate(ANTES + ['programado', 'publicado', 'analizado'])}

args = sys.argv[1:]
PRUEBA = '--prueba' in args
SIN_NOTAS = '--sin-notas' in args or PRUEBA
RUTA_MC = args[args.index('--metricool') + 1] if '--metricool' in args else None
ahora = datetime.datetime.now().astimezone()
hoy = ahora.date().isoformat()


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def yt_id(url):
    m = re.search(r'(?:youtu\.be/|v=|/shorts/)([\w-]{11})', str(url or ''))
    return m.group(1) if m else None


# ---------- 1. YouTube ----------
def youtube():
    spec = importlib.util.spec_from_file_location('canal', YT_ANALISIS)
    canal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(canal)  # solo define funciones y lee la configuración
    ch = canal.get('https://www.googleapis.com/youtube/v3/channels', part='contentDetails', mine='true')['items'][0]
    up = ch['contentDetails']['relatedPlaylists']['uploads']
    ids, tok = [], None
    while True:
        r = canal.get('https://www.googleapis.com/youtube/v3/playlistItems', part='contentDetails', playlistId=up,
                      maxResults=50, **({'pageToken': tok} if tok else {}))
        ids += [i['contentDetails']['videoId'] for i in r['items']]
        tok = r.get('nextPageToken')
        if not tok or len(ids) >= 200:
            break
    vids = []
    for i in range(0, len(ids), 50):
        r = canal.get('https://www.googleapis.com/youtube/v3/videos', part='snippet,status,contentDetails', id=','.join(ids[i:i + 50]))
        for v in r['items']:
            st, sn = v['status'], v['snippet']
            seg = canal.seg(v['contentDetails']['duration'])
            if st.get('publishAt') and st.get('privacyStatus') == 'private':
                estado, cuando = 'programado', st['publishAt']
            elif st.get('privacyStatus') == 'public':
                estado, cuando = 'publicado', sn['publishedAt']
            else:
                continue  # ocultos y privados (p. ej. vídeos para clientes): fuera del panel
            local = datetime.datetime.fromisoformat(cuando.replace('Z', '+00:00')).astimezone()
            vids.append(dict(id=v['id'], titulo=sn['title'], tipo='short' if seg <= 180 else 'largo', estado=estado,
                             fecha=local.date().isoformat(), hora=local.strftime('%H:%M'),
                             url=f"https://youtu.be/{v['id']}" if seg > 180 else f"https://www.youtube.com/shorts/{v['id']}"))
    desde = (ahora.date() - datetime.timedelta(days=90)).isoformat()
    vids = [v for v in vids if v['tipo'] == 'largo' or v['fecha'] >= desde]  # Shorts: solo los 90 últimos días
    vids.sort(key=lambda v: v['fecha'] + v['hora'])
    return vids


# ---------- 2. Metricool ----------
def metricool(raw, largos):
    posts = raw.get('data', raw) if isinstance(raw, dict) else raw
    piezas = []
    for p in posts:
        if p.get('draft'):
            continue
        fecha, hora = p['publicationDate']['dateTime'][:10], p['publicationDate']['dateTime'][11:16]
        texto = p.get('text') or ''
        ig_tipo = (p.get('instagramData') or {}).get('type') or ''
        for pr in p.get('providers', []):
            red = pr.get('network')
            st = (pr.get('status') or '').upper()
            estado = 'publicado' if st == 'PUBLISHED' else 'error' if st in ('ERROR', 'FAILED') else 'programado'
            if red == 'instagram':
                tipo = 'trial_reel' if ig_tipo == 'TRIAL_REEL' else 'reel' if ig_tipo in ('REEL', '') else ig_tipo.lower()
            elif red == 'youtube':
                tipo = (p.get('youtubeData') or {}).get('type', 'short')
            else:
                tipo = 'post'
            m = re.search(r'Vídeo completo:\s*https?://youtu\.be/([\w-]{11})', texto)
            piezas.append(dict(fecha=fecha, hora=hora, red=red, tipo=tipo, estado=estado,
                               titulo=(p.get('youtubeData') or {}).get('title') or '', texto=texto.split('\n')[0][:160],
                               url=pr.get('publicUrl') or '', largo=m.group(1) if m else None))
    # Un clip = el trial reel de Instagram y el Short de YouTube que salen a la misma hora
    grupos = {}
    for x in sorted(piezas, key=lambda x: (x['fecha'], x['hora'])):
        clip = x['tipo'] in ('trial_reel', 'short')
        k = (x['fecha'], x['hora'], 'clip' if clip else x['red'] + x['texto'][:40])
        g = grupos.setdefault(k, dict(fecha=x['fecha'], hora=x['hora'], clase='clip' if clip else 'reel' if x['tipo'] == 'reel' else 'otro',
                                      titulo='', texto='', redes={}, largo=None))
        g['redes'][x['red']] = dict(tipo=x['tipo'], estado=x['estado'], url=x['url'])
        g['titulo'] = g['titulo'] or x['titulo']
        g['texto'] = g['texto'] or x['texto']
        g['largo'] = g['largo'] or x['largo']
    clips = list(grupos.values())
    # Sin enlace explícito, el clip cuelga del último vídeo largo que sale ese día o antes
    pubs = sorted((v for v in largos if v['tipo'] == 'largo'), key=lambda v: v['fecha'])
    for c in clips:
        estados = {r['estado'] for r in c['redes'].values()}
        c['estado'] = 'error' if 'error' in estados else 'programado' if 'programado' in estados else 'publicado'
        if c['clase'] == 'clip' and not c['largo']:
            prev = [v for v in pubs if v['fecha'] <= c['fecha']]
            c['largo'] = prev[-1]['id'] if prev else None
            c['largo_deducido'] = True
    return clips


# ---------- 3. Notas ----------
FM = re.compile(r'^---\n(.*?)\n---', re.S)


def leer_notas():
    notas = []
    for carpeta in CARPETAS:
        for dp, _, fs in os.walk(os.path.join(BOVEDA, carpeta)):
            for f in fs:
                if not f.endswith('.md'):
                    continue
                p = os.path.join(dp, f)
                t = open(p, encoding='utf-8').read()
                m = FM.match(t)
                if not m:
                    continue
                fm = {}
                for line in m.group(1).split('\n'):
                    mm = re.match(r'^([a-z_]+):\s*(.*)$', line)
                    if mm:
                        fm[mm.group(1)] = mm.group(2).strip().strip('"\'')
                if fm.get('tipo') != 'contenido' or fm.get('plantilla') == 'true' or fm.get('canal') != 'mohadietista':
                    continue
                if fm.get('formato') not in ('largo', 'reel'):
                    continue
                for k in ('fecha_objetivo', 'fecha_publicacion'):
                    if not re.match(r'^\d{4}-\d{2}-\d{2}$', fm.get(k, '')):
                        fm[k] = ''
                notas.append(dict(path=p, rel=os.path.relpath(p, BOVEDA), fm=fm, texto=t,
                                  nombre=re.sub(r'^\d{4}-\d{2}-\d{2} - ', '', f[:-3])))
    return notas


def poner(texto, clave, valor):
    m = FM.match(texto)
    lineas = m.group(1).split('\n')
    nueva = f'{clave}: {valor}'
    for i, l in enumerate(lineas):
        if re.match(rf'^{clave}:', l):
            lineas[i] = nueva
            break
    else:
        lineas.append(nueva)
    return '---\n' + '\n'.join(lineas) + '\n---' + texto[m.end():]


def emparejar(notas, videos, clips):
    """Devuelve [(nota, dict(estado, fecha, url, fuente))]."""
    pares, usados = [], set()
    largos = [v for v in videos if v['tipo'] == 'largo' and v['estado'] in ('programado', 'publicado')]
    for n in (n for n in notas if n['fm']['formato'] == 'largo'):
        fm, v = n['fm'], None
        vid = yt_id(fm.get('url'))
        if vid:
            v = next((x for x in largos if x['id'] == vid), None)
        if not v:
            titulos = {norm(fm.get('titulo_publicado')), norm(n['nombre'])} - {''}
            v = next((x for x in largos if norm(x['titulo']) in titulos and x['id'] not in usados), None)
        if not v and fm.get('fecha_objetivo'):
            mismo = [x for x in largos if x['fecha'] == fm['fecha_objetivo'] and x['id'] not in usados]
            v = mismo[0] if len(mismo) == 1 else None
        if v:
            usados.add(v['id'])
            pares.append((n, dict(estado=v['estado'], fecha=v['fecha'], hora=v['hora'], url=v['url'], fuente='YouTube', id=v['id'])))
    reels = [c for c in clips if c['clase'] == 'reel']
    for n in (n for n in notas if n['fm']['formato'] == 'reel'):
        fm, c = n['fm'], None
        if fm.get('url'):
            c = next((x for x in reels if any(r['url'] == fm['url'] for r in x['redes'].values())), None)
        if not c and fm.get('fecha_objetivo'):
            mismo = [x for x in reels if x['fecha'] == fm['fecha_objetivo'] and id(x) not in usados]
            c = mismo[0] if len(mismo) == 1 else None
        if c:
            usados.add(id(c))
            ig = c['redes'].get('instagram', {})
            pares.append((n, dict(estado=c['estado'], fecha=c['fecha'], hora=c['hora'], url=ig.get('url', ''), fuente='Metricool')))
            c['nota'] = n['rel']
    return pares


def actualizar(pares):
    cambios = []
    for n, real in pares:
        fm, t, hechos = n['fm'], n['texto'], []
        fase = fm.get('fase', '')
        if real['estado'] in ('programado', 'publicado') and ORDEN.get(fase, -1) < ORDEN[real['estado']] and fase in ORDEN:
            t = poner(t, 'fase', real['estado'])
            hechos.append(f"fase {fase} → {real['estado']}")
        if real['estado'] == 'publicado':
            if not fm.get('fecha_publicacion'):
                t = poner(t, 'fecha_publicacion', real['fecha'])
                hechos.append('fecha_publicacion ' + real['fecha'])
            if not fm.get('url') and real.get('url'):
                t = poner(t, 'url', real['url'])
                hechos.append('url')
        if hechos:
            cambios.append(dict(nota=n['rel'], cambios=hechos, fuente=real['fuente']))
            if not SIN_NOTAS:
                with open(n['path'], 'w', encoding='utf-8') as f:
                    f.write(t)
    return cambios


# ---------- Principal ----------
anterior = {}
if os.path.exists(SALIDA):
    try:
        anterior = json.load(open(SALIDA, encoding='utf-8'))
    except Exception:
        anterior = {}

out = dict(generado=ahora.isoformat(timespec='minutes'), aviso='Lo genera la tarea «panel-contenido». No editar a mano: se sobrescribe.')
try:
    videos = youtube()
    out['youtube'] = dict(ok=True, actualizado=out['generado'], videos=videos)
except BaseException as e:  # canal.py sale con sys.exit si caduca el permiso
    videos = (anterior.get('youtube') or {}).get('videos', [])
    out['youtube'] = dict(ok=False, error=str(e)[:300], actualizado=(anterior.get('youtube') or {}).get('actualizado'), videos=videos)

if RUTA_MC:
    try:
        clips = metricool(json.load(open(RUTA_MC, encoding='utf-8')), videos)
        out['metricool'] = dict(ok=True, actualizado=out['generado'], piezas=clips)
    except Exception as e:
        out['metricool'] = dict(ok=False, error=str(e)[:300], **{k: v for k, v in (anterior.get('metricool') or {}).items() if k in ('actualizado', 'piezas')})
else:
    out['metricool'] = anterior.get('metricool') or dict(ok=False, error='Aún no hay volcado de Metricool', piezas=[])
clips = out['metricool'].get('piezas', [])

notas = leer_notas()
pares = emparejar(notas, videos, clips)
out['notas_actualizadas'] = actualizar(pares)
out['emparejadas'] = {n['rel']: r for n, r in pares}

if PRUEBA:
    for v in videos[-12:]:
        print('YT', v['fecha'], v['hora'], v['tipo'], v['estado'], v['titulo'][:60])
    for c in clips:
        print('MC', c['fecha'], c['clase'], c['estado'], ','.join(c['redes']), c['largo'], 'deducido' if c.get('largo_deducido') else '', (c['titulo'] or c['texto'])[:50])
    for r, m in out['emparejadas'].items():
        print('PAR', r[-70:], m['estado'], m['fecha'])
    for c in out['notas_actualizadas']:
        print('CAMBIO', c['nota'][-70:], c['cambios'])
else:
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"YouTube: {'ok' if out['youtube']['ok'] else 'ERROR ' + out['youtube'].get('error', '')} · {len(videos)} vídeos")
    print(f"Metricool: {'ok' if out['metricool'].get('ok') else 'sin datos nuevos'} · {len(clips)} piezas")
    for c in out['notas_actualizadas']:
        print(f"Nota {'(sin escribir) ' if SIN_NOTAS else ''}{c['nota']}: {', '.join(c['cambios'])} ({c['fuente']})")
