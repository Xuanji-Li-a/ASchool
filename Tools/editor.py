"""ASchool local map editor. No external packages and no file upload endpoint."""
import argparse
from datetime import datetime
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import secrets
import subprocess
import threading
import webbrowser

if __package__:
    from . import campus, streets, massing, network
    from .rivers import rectangle, overlap
else:
    import campus, streets, massing, network
    from rivers import rectangle, overlap

STATIC = Path(__file__).with_name('editor')
ROOT = campus.ROOT
JIADING = ROOT/'Data/Jiading/campus.json'
TILES = ROOT/'Saved/Jiading'
LIMIT = 2_000_000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def outline(model):
    return dict(a=model.a, b=model.b, floors=model.f, height=round(model.h*model.f, 3))


def preview(data, yard, templates):
    # Return the actual sampled shorelines, automatic access roads and bridge footprints.
    def xy(p):
        return [round(v, 3) for v in p]

    water = []
    for r in yard.rivers:
        right = [s.at(-s.width/2) for s in r.sections]
        left = [s.at(s.width/2) for s in reversed(r.sections)]
        water.append(dict(rim=list(map(xy, r.rim)), surface=list(map(xy, right+left))))
    for lake in yard.lakes:
        water.append(dict(rim=list(map(xy, lake.rim)),
                          surface=[xy(s.at(s.width/2)) for s in lake.sections]))
    bridges = [list(d) for r in yard.rivers for d in r.bridges]
    warnings = []
    for s in yard.spaces:
        if s.kind!='parking': continue
        # At least one end of the aisle should meet a driveway.
        ends=[s.at(sign*s.w/2,0 if len(s.rows)==2 else 2.65) for sign in (-1,1)]
        mouths=[rectangle(*p,1,1) for p in ends]
        if not any(overlap(box,poly) for box in mouths for poly in
                   [rectangle(*r) for r in yard.paths]+[q for road in yard.streets for q in road.outer]):
            warnings.append(f"{s.id} 的停车通道两端均未连接道路")
    for i,(pts,width) in enumerate(yard.routes):
        spec=data['paths'][i]
        polygons=([rectangle(*yard.paths[yard.manual.index(i)])] if streets.legacy(spec)
                  else next(r.outer for r in yard.streets if r.index==i))
        for b in data['buildings']:
            m = templates[b['type']]
            poly = [campus.project(b, *v) for v in rectangle(0, 0, m.a*2, m.b*2)]
            if any(overlap(poly,road) for road in polygons):
                warnings.append(f"道路 {i+1} 与 {b['id']} 楼体相交，请核对位置")
        for o in yard.outlines:
            if any(overlap(t,q) for t in o.triangles for q in polygons):
                warnings.append(f"道路 {i+1} 与 {o.id} 楼体相交，请核对位置")
    return dict(water=water, roads=yard.paths, bridges=bridges, warnings=warnings[:8],
                lamps=[xy(p) for p,head in yard.lamps], trees=[xy(p) for p,h in yard.trees],
                curbs=[[xy(a),xy(b)] for a,b in yard.curbs],
                stalls=[len(s.rows)*s.count for s in yard.spaces],
                routes=[pts for pts,w in yard.routes],junctions=yard.junctions,
                decks=[span for road in yard.streets for span in road.spans],
                links=[r.spine for r in yard.streets if r.index>=len(yard.routes)])


def encode(data):
    # Keep each building or road on one line for readable Git diffs.
    def line(o):
        return json.dumps(o, ensure_ascii=False, allow_nan=False, separators=(',', ': '))
    rows = []
    for key, value in data.items():
        if key in ('paths','lakes','rivers','buildings','outlines','spaces','marks','masses','surveyRoads','waterAreas') and value:
            body = '[\n    '+',\n    '.join(map(line,value))+'\n  ]'
        else:
            body = line(value)
        rows.append('  '+line(key)+': '+body)
    return ('{\n'+',\n'.join(rows)+'\n}\n').encode('utf-8')


class Editor:
    def __init__(self, path=campus.LAYOUT, allow_build=True, survey=False):
        self.path = path
        self.backups = ROOT/'Saved'/'LayoutBackups'
        self.survey = survey
        self.atlas = None
        if survey:
            self.backups /= 'Jiading'
            if (TILES/'manifest.json').is_file():
                self.atlas = json.loads((TILES/'manifest.json').read_text(encoding='utf8'))
                if not (TILES/'official.jpg').is_file():
                    self.atlas['official'] = None
        self.allow_build = allow_build and path == (JIADING if survey else campus.LAYOUT)
        self.lock = threading.Lock()
        self.job = dict(state='idle')
        self.token = secrets.token_hex(24)

    def project(self):
        with self.lock:
            raw = self.path.read_bytes()
        source=TILES/'buildings.json'
        originals=[]
        if self.survey and source.is_file():
            originals=json.loads(source.read_bytes())
            massing.validate(originals)
        return dict(data=json.loads(raw), revision=digest(raw),
                    originals=originals,
                    models=dict(teaching=outline(campus.Building(campus.read(campus.DEFAULT))),
                                dorm=outline(campus.Dorm(campus.read(campus.DORM)))),
                    survey=self.survey, atlas=self.atlas, canBuild=self.allow_build, job=self.job)

    def commit(self, data, revision, build=False):
        if build and not self.allow_build:
            raise ValueError('此实例已禁用 UE 生成')
        with self.lock:
            if self.job['state']=='running':
                raise ValueError('正在生成 UE 场景，请等待生成结束')
            raw = self.path.read_bytes()
            if revision != digest(raw):
                raise ValueError('磁盘上的配置已经改变，请先导出草稿，再重新载入工程')
            backup = None
            if json.loads(raw) != data:
                content = encode(data)
                self.backups.mkdir(parents=True, exist_ok=True)
                backup = 'campus-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json'
                (self.backups/backup).write_bytes(raw)
                temp = self.path.with_suffix('.'+secrets.token_hex(6)+'.partial')
                try:
                    temp.write_bytes(content)
                    os.replace(temp,self.path)
                finally:
                    temp.unlink(missing_ok=True)
                raw = content
            if build:
                self.job = dict(state='running')
                threading.Thread(target=self.generate, daemon=False).start()
            return dict(revision=digest(raw), backup=backup, job=self.job)

    def generate(self):
        log = ROOT/'Build/Logs/LayoutCampus.log'
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open('wb') as out:
                result = subprocess.run(['cmd.exe','/d','/c','UE5.bat','Jiading' if self.survey else 'Campus'],
                                        cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
            self.job = dict(state='failed' if result.returncode else 'done')
        except OSError as exc:
            self.job = dict(state='failed', error=str(exc))

    def operate(self, action, body):
        if action == 'project':
            return self.project()
        if action == 'status':
            return self.job
        if action not in ('validate','save','build'):
            raise ValueError('未知操作')
        data = body['data']
        if not isinstance(data,dict) or len(data.get('paths',[]))>512:
            raise ValueError('需要校园 JSON 对象，最多支持 512 条道路')
        layout = data.copy()
        if self.survey:
            if data.get('size') != [2000,2400]:
                raise ValueError('嘉定标定场地固定为 2000 × 2400 m')
            massing.validate(layout.pop('masses',[]))
            network.validate(layout.pop('surveyRoads',[]),layout.pop('waterAreas',[]))
            seen = set()
            for mark in campus.array(layout.pop('marks',[])):
                campus.fields(mark,('id','position'))
                name = mark['id']
                if not isinstance(name,str) or not name.strip() or len(name)>64 or name.casefold() in seen:
                    raise ValueError('标记名称应唯一，长度为 1–64 个字符')
                seen.add(name.casefold())
                for value,limit in zip(campus.array(mark['position'],3),(1000,1200,500)):
                    campus.number(value,-limit,limit)
        templates, yard = campus.prepare(layout,survey=self.survey)
        result = preview(layout,yard,templates)
        if action!='validate':
            result.update(self.commit(data,body['revision'],action=='build'))
        return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, payload, kind='application/json', code=200, cache=False):
        if isinstance(payload,dict):
            payload=json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',kind if cache else kind+'; charset=utf-8')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','private, max-age=86400, immutable' if cache else 'no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (ConnectionError, BrokenPipeError):
            pass

    def local(self):
        return self.headers.get('Host') == self.server.host

    def do_GET(self):
        files={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),
               '/atlas.js':('atlas.js','text/javascript'),'/app.js':('app.js','text/javascript'),
               '/survey-tools.js':('survey-tools.js','text/javascript'),
               '/masses.js':('masses.js','text/javascript'),'/network.js':('network.js','text/javascript')}
        atlas=self.server.editor.atlas
        if self.local() and atlas and self.path.startswith('/atlas/'+atlas['version']+'/'):
            key=self.path.split('/',3)[-1]
            if re.fullmatch(r'(plan|roof|road|green|water)/[0-4]-\d{1,2}-\d{1,2}\.png|official\.jpg',key):
                try:
                    payload=(TILES/key).read_bytes()
                except FileNotFoundError:
                    return self.send_error(404)
                return self.send(payload,'image/png' if key.endswith('.png') else 'image/jpeg',cache=True)
        if not self.local() or self.path not in files:
            return self.send_error(404)
        name,kind=files[self.path]
        data=(STATIC/name).read_bytes()
        if self.path=='/':
            data=data.replace(b'__TOKEN__',self.server.editor.token.encode())
        self.send(data,kind)

    def do_POST(self):
        if (not self.local() or self.headers.get('Origin')!='http://'+self.server.host or
            self.headers.get('X-Editor')!=self.server.editor.token or
            self.headers.get_content_type()!='application/json' or not self.path.startswith('/api/')):
            return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=LIMIT:
                raise ValueError('请求体超过限制或为空')
            body=json.loads(self.rfile.read(n))
            result=self.server.editor.operate(self.path[5:],body)
            self.send(result)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,ArithmeticError,RecursionError,OSError) as e:
            self.send(dict(error=str(e)),code=400)


def serve(editor,port):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.host=f'127.0.0.1:{server.server_port}'
    server.editor=editor
    return server


def main():
    args=argparse.ArgumentParser()
    args.add_argument('--port',type=int,default=8051)
    args.add_argument('--no-browser',action='store_true')
    args.add_argument('--sample',action='store_true',help='edit the original UE demo')
    opt=args.parse_args()
    with serve(Editor() if opt.sample else Editor(JIADING,survey=True),opt.port) as server:
        url='http://'+server.host+'/'
        print('ASchool Layout 0.5.7   '+url+'   Ctrl+C to stop')
        if not opt.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=='__main__':
    main()
