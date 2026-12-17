"""Render prompt-planned, video-backed liquid glass cards. See LIQUID_VIDEO.md."""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

import moderngl
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

from main import font

ROOT = Path(__file__).resolve().parent
MAX_ELEMENTS = 16
VERTEX = '#version 330\nin vec2 position; void main(){gl_Position=vec4(position,0.,1.);}'


@lru_cache(maxsize=256)
def display_font(size,weight,optical):
    path=ROOT/'assets/fonts/InterVariable.ttf'
    if not path.exists(): return font(size,weight>=600)
    face=ImageFont.truetype(str(path),size)
    face.set_variation_by_axes([optical,weight])
    return face


def content_size(spec,scene,output_width):
    panel=scene['panel']
    ratio=panel['height']*spec['height']/(panel['width']*spec['width'])
    # Render type at twice its export size, even when the panel expands during a morph.
    max_width=max(s['panel']['width'] for s in spec['scenes'])
    w=max(1000,round(2*output_width*max_width))
    w=min(w,4096,round(4096/ratio))
    return w,max(1,round(w*ratio))


def premultiplied_bytes(image):
    rgba=np.asarray(image).astype(np.uint16)
    rgba[:,:,:3]=(rgba[:,:,:3]*rgba[:,:,3:4]+127)//255
    return rgba.astype(np.uint8).tobytes()


def clamp(x, lo=0., hi=1.):
    return max(lo, min(hi, x))


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


def spring(x):
    """Critically damped settle with a tiny, smooth overshoot."""
    return 1-math.exp(-7*max(x, 0))*math.cos(7*max(x, 0))


def color(value):
    return tuple(v/255 for v in ImageColor.getrgb(value)[:3])


def number(value, label, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError(f'{label} must be a number between {lo} and {hi}.')
    return value


def validate(spec, base=ROOT):
    """Normalize concise hand-authored specs and reject invalid plans before encoding."""
    spec = json.loads(json.dumps(spec))
    if not isinstance(spec,dict): raise ValueError('The video specification must be a JSON object.')
    spec.setdefault('width',1280); spec.setdefault('height',720); spec.setdefault('fps',60)
    spec.setdefault('brand','VANISH'); spec.setdefault('transition',.9); spec.setdefault('audio','')
    for key in ('width','height','fps'):
        number(spec[key],key,1,4096 if key!='fps' else 120)
        if not isinstance(spec[key],int): raise ValueError(f'{key} must be an integer.')
    if spec['width']%2 or spec['height']%2: raise ValueError('Video dimensions must be even.')
    number(spec['transition'],'transition',.3,2.)
    scenes=spec.get('scenes')
    if not isinstance(scenes,list) or not 1<=len(scenes)<=30:
        raise ValueError('Provide 1–30 scenes.')
    for i,s in enumerate(scenes):
        if not isinstance(s,dict): raise ValueError(f'Scene {i+1} must be an object.')
        number(s.get('duration'),f'Scene {i+1} duration',1.5,60)
        if s['duration']<spec['transition']+1:
            raise ValueError(f'Scene {i+1}: allow at least one second after the transition.')
        s.setdefault('background','city'); s.setdefault('background_start',0)
        number(s['background_start'],'background_start',0,86400)
        if not isinstance(s['background'],str): raise ValueError('background must be a local path or "city".')
        if s['background'] not in ('city','velvet'):
            path=(Path(base)/s['background']).resolve()
            if not path.is_file(): raise ValueError(f'Background not found: {path}')
            s['background']=str(path)
        panel=s.setdefault('panel',{})
        if not isinstance(panel,dict): raise ValueError(f'Scene {i+1}: panel must be an object.')
        for key,val in dict(cx=.5,cy=.5,width=.48,height=.43,radius=.05,blur=10.,refraction=.8,tint='#DDEAF2',tint_opacity=.12).items():
            panel.setdefault(key,val)
        for key in ('cx','cy'): number(panel[key],key,0,1)
        for key in ('width','height'): number(panel[key],key,.15,.94)
        for key in ('cx','cy'):
            half=panel['width' if key=='cx' else 'height']/2
            if panel[key]-half<.01 or panel[key]+half>.99:
                raise ValueError(f'Scene {i+1}: panel must fit within the screen.')
        number(panel['radius'],'radius',.005,.2)
        number(panel['blur'],'blur',0,40)
        number(panel['refraction'],'refraction',0,3)
        number(panel['tint_opacity'],'tint_opacity',0,.65)
        color(panel['tint'])
        elements=s.get('elements')
        if not isinstance(elements,list) or not 1<=len(elements)<=MAX_ELEMENTS:
            raise ValueError(f'Scene {i+1} needs 1–{MAX_ELEMENTS} elements.')
        for j,e in enumerate(elements):
            if not isinstance(e,dict): raise ValueError(f'Scene {i+1}: every element must be an object.')
            for key,val in dict(type='text',text='',x=.08,y=.08,width=.84,height=.05,size=.045,
                                color='#FFFFFF',align='left',bold=False,delay=.30+j*.09,
                                weight=600 if e.get('bold') else 400,tracking=0.,leading=1.17).items():
                e.setdefault(key,val)
            if e['type'] not in ('text','route','pin','progress','line'): raise ValueError('Unknown element type.')
            if e['align'] not in ('left','center','right'): raise ValueError('align must be left, center or right.')
            if not isinstance(e['text'],str) or len(e['text'])>400: raise ValueError('Text must be a string up to 400 characters.')
            if not isinstance(e['bold'],bool): raise ValueError('bold must be boolean.')
            for key in ('x','y'): number(e[key],key,0,1)
            for key in ('width','height'): number(e[key],key,.001,1)
            number(e['size'],'size',.01,.3)
            number(e['weight'],'weight',100,900)
            number(e['tracking'],'tracking',-.08,.4)
            number(e['leading'],'leading',.9,2.)
            number(e['delay'],'delay',0,s['duration']-.4)
            color(e['color'])
    if spec['audio']:
        path=(Path(base)/spec['audio']).resolve()
        if not path.is_file(): raise ValueError(f'Audio not found: {path}')
        spec['audio']=str(path)
    return spec


def text_layer(element, size):
    """One RGBA layer per element lets the GPU stagger text independently."""
    w,h=size
    e=element
    im=Image.new('RGBA',size)
    d=ImageDraw.Draw(im)
    x,y=e['x']*w,e['y']*h
    ew,eh=e['width']*w,e['height']*h
    c=e['color']
    if e['type']=='text':
        # Preserve copy: wrap and shrink to the requested box, with an explicit failure if it cannot fit.
        fs=round(e['size']*w)
        lines=[]
        weight=e.get('weight',600 if e['bold'] else 400)
        tracking=e.get('tracking',0.)
        def length(value,face):
            return d.textlength(value,font=face)+max(0,len(value)-1)*tracking*face.size
        for trial in range(fs,9,-1):
            f=display_font(trial,weight,32 if e['size']>=.04 else 14); lines=[]
            for paragraph in e['text'].split('\n'):
                line=''
                for word in paragraph.split():
                    proposed=f'{line} {word}'.strip()
                    if length(proposed,f)>ew and line:
                        lines.append(line); line=word
                    else: line=proposed
                lines.append(line)
            line_h=trial*e.get('leading',1.17)
            if len(lines)*line_h<=eh and all(length(line,f)<=ew for line in lines): break
        else:
            raise ValueError(f'Text does not fit its element box: {e["text"]!r}')
        if x+ew>w+1 or y+len(lines)*line_h>h+1:
            raise ValueError(f'Text box extends beyond the glass card: {e["text"]!r}')
        for k,line in enumerate(lines):
            tw=length(line,f)
            dx=x+(ew-tw)/2 if e['align']=='center' else x+ew-tw if e['align']=='right' else x
            # Shared ascender anchor holds a stable baseline across different letter shapes.
            if tracking:
                for n,char in enumerate(line):
                    offset=d.textlength(line[:n+1],font=f)-d.textlength(char,font=f)+n*tracking*f.size
                    d.text((dx+offset,y+k*line_h),char,font=f,fill=c,anchor='la')
            else:
                d.text((dx,y+k*line_h),line,font=f,fill=c,anchor='la')
    elif e['type']=='line':
        d.line((x,y,x+ew,y),fill=c,width=max(1,round(w*.0015)))
    elif e['type']=='pin':
        r=ew/2; cx=x+r; cy=y+r
        d.ellipse((x,y,x+ew,y+ew),outline=c,width=max(2,round(w*.003)))
        d.ellipse((cx-r*.24,cy-r*.24,cx+r*.24,cy+r*.24),fill=c)
        d.line((cx,cy+r,cx,cy+r*1.4),fill=c,width=max(2,round(w*.003)))
    elif e['type']=='route':
        points=[(x+ew*a,y+eh*b) for a,b in [(0,.08),(.24,.20),(.31,.43),(.56,.48),(.48,.7),(.79,.83),(1.,.95)]]
        d.line(points,fill=c,width=max(2,round(w*.003)),joint='curve')
        for px,py in (points[0],points[-1]):
            r=w*.01; d.ellipse((px-r,py-r,px+r,py+r),fill=c)
    elif e['type']=='progress':
        d.line((x,y+eh/2,x+ew,y+eh/2),fill='#9DADB0',width=max(2,round(w*.002)))
        d.line((x,y+eh/2,x+ew*.66,y+eh/2),fill=c,width=max(2,round(w*.004)))
        for frac in (0,.66,1):
            r=w*.009; cx=x+ew*frac; cy=y+eh/2
            d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=c)
    return im


class VideoSource:
    """Sequential FFmpeg decoder; supports cover-crop, looping and explicit source offsets."""
    def __init__(self,path,start,width,height,fps):
        self.path=path; self.start=start; self.w=width; self.h=height; self.fps=fps
        self.proc=None; self.index=-1; self.data=None; self.log=None

    def at(self,t):
        target=max(0,round(t*self.fps))
        if self.proc is None:
            self.log=tempfile.TemporaryFile()
            command=['ffmpeg','-v','error','-nostdin','-stream_loop','-1','-ss',str(self.start+target/self.fps),
                     '-i',self.path,'-an','-vf',f'scale={self.w}:{self.h}:force_original_aspect_ratio=increase,crop={self.w}:{self.h},fps={self.fps}',
                     '-f','rawvideo','-pix_fmt','rgb24','-']
            self.proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=self.log)
            self.index=target-1
        if target<self.index: raise ValueError('Background decoding requires increasing frame times.')
        while self.index<target:
            need=self.w*self.h*3
            chunks=[]
            while need:
                data=self.proc.stdout.read(need)
                if not data:
                    self.log.seek(0)
                    raise RuntimeError(f'Cannot decode background {self.path}: {self.log.read().decode(errors="replace")[-1000:]}')
                chunks.append(data); need-=len(data)
            self.data=b''.join(chunks); self.index+=1
        return self.data

    def close(self):
        if self.proc:
            self.proc.stdout.close()
            if self.proc.poll() is None: self.proc.terminate()
            try: self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait()
            self.log.close()


class Renderer:
    def __init__(self,spec,width=None,height=None,fps=None):
        self.spec=spec; self.w=width or spec['width']; self.h=height or round(self.w*spec['height']/spec['width']/2)*2
        self.fps=fps or spec['fps']
        if self.w%2 or self.h%2 or min(self.w,self.h,self.fps)<=0: raise ValueError('Use positive even dimensions and a positive frame rate.')
        self.ctx=moderngl.create_context(standalone=True)
        self.vbo=self.ctx.buffer(np.array([-1,-1,1,-1,-1,1,1,1],dtype='f4').tobytes())
        self.programs={};self.vaos={}
        for name in ('cards','blur','city','velvet'):
            prog=self.ctx.program(vertex_shader=VERTEX,fragment_shader=(ROOT/f'shaders/{name}.frag').read_text())
            self.programs[name]=prog;self.vaos[name]=self.ctx.simple_vertex_array(prog,self.vbo,'position')
        self.output=self.ctx.simple_framebuffer((self.w,self.h),components=3)
        self.city_targets=[self.target((self.w,self.h)) for _ in range(2)]
        self.video_textures=[self.ctx.texture((self.w,self.h),3) for _ in range(2)]
        bw=max(2,self.w//2);bh=max(2,self.h//2)
        self.blur_targets=[self.target((bw,bh)) for _ in range(2)]
        for tex in self.video_textures: self.setup_texture(tex)
        self.contents=[]
        for scene in spec['scenes']:
            size=content_size(spec,scene,self.w)
            data=b''.join(premultiplied_bytes(text_layer(e,size)) for e in scene['elements'])
            tex=self.ctx.texture_array((*size,len(scene['elements'])),4,data)
            self.setup_texture(tex)
            tex.build_mipmaps();tex.filter=(moderngl.LINEAR_MIPMAP_LINEAR,moderngl.LINEAR)
            self.contents.append(tex)
        self.starts=np.cumsum([0]+[s['duration'] for s in spec['scenes']]).tolist()
        self.duration=self.starts[-1];self.sources={}

    @staticmethod
    def setup_texture(tex):
        tex.filter=(moderngl.LINEAR,moderngl.LINEAR); tex.repeat_x=tex.repeat_y=False

    def target(self,size):
        tex=self.ctx.texture(size,3);self.setup_texture(tex)
        return tex,self.ctx.framebuffer(color_attachments=[tex])

    def draw(self,name): self.vaos[name].render(moderngl.TRIANGLE_STRIP)

    def background(self,index,t,slot):
        scene=self.spec['scenes'][index]
        if scene['background'] in ('city','velvet'):
            tex,fbo=self.city_targets[slot];fbo.use()
            name=scene['background'];prog=self.programs[name];prog['resolution'].value=(self.w,self.h)
            # Global time keeps procedural scenery continuous through card changes.
            prog['time'].value=t+self.starts[index]
            self.draw(name)
            return tex
        if index not in self.sources:
            self.sources[index]=VideoSource(scene['background'],scene['background_start'],self.w,self.h,self.fps)
        tex=self.video_textures[slot];tex.write(self.sources[index].at(t))
        return tex

    def frame(self,t):
        if not 0<=t<self.duration: raise ValueError(f'Time must be between 0 and {self.duration}.')
        i=min(len(self.contents)-1,int(np.searchsorted(self.starts,t,side='right')-1))
        prev=max(0,i-1);local=t-self.starts[i];transition=self.spec['transition']
        k=smooth(local/transition) if i else 1.
        current=self.spec['scenes'][i];old=self.spec['scenes'][prev]
        for index in list(self.sources):
            if index not in (i,prev): self.sources.pop(index).close()
        a=self.background(prev,t-self.starts[prev],0)
        b=self.background(i,local,1)
        a.use(0);b.use(1)
        blur=self.programs['blur']
        blur['source'].value=0;blur['other'].value=1;blur['blend'].value=k
        bw,bh=self.blur_targets[0][0].size;blur['resolution'].value=(bw,bh)
        blur_size=(old['panel']['blur']*(1-k)+current['panel']['blur']*k)*self.h/720
        blur['direction'].value=(blur_size/self.w,0.)
        self.blur_targets[0][1].use();self.draw('blur')
        self.blur_targets[0][0].use(0);self.blur_targets[0][0].use(1)
        blur['blend'].value=0.;blur['direction'].value=(0.,blur_size/self.h)
        self.blur_targets[1][1].use();self.draw('blur')
        a.use(0);b.use(1);self.blur_targets[1][0].use(2)
        self.contents[prev].use(3);self.contents[i].use(4)
        self.output.use();prog=self.programs['cards']
        for key,value in dict(background_a=0,background_b=1,blurred=2,content_a=3,content_b=4,
                              resolution=(self.w,self.h),transition=k,local_time=local,
                              first_scene=float(i==0),count_a=len(old['elements']),count_b=len(current['elements']),
                              time=t,
                              last_fade=1-smooth((t-(self.duration-.5))/.5)).items():
            if key in prog: prog[key].value=value
        panel={key:old['panel'][key]*(1-k)+current['panel'][key]*k for key in ('cx','cy','width','height','radius','blur','refraction','tint_opacity')}
        enter=spring(local/.90) if i==0 else 1.
        panel['width']*=.88+.12*enter;panel['height']*=.88+.12*enter
        panel['cy']+=.035*(1-enter)
        prog['panel'].value=tuple(panel[key] for key in ('cx','cy','width','height'))
        prog['radius'].value=panel['radius'];prog['refraction'].value=panel['refraction']
        tint=np.array(color(old['panel']['tint']))*(1-k)+np.array(color(current['panel']['tint']))*k
        prog['tint'].value=(*tint,panel['tint_opacity'])
        prog['opacity'].value=smooth(local/.4) if i==0 else 1.
        for name,scene in [('delays_a',old),('delays_b',current)]:
            if name in prog: prog[name].value=[e['delay'] for e in scene['elements']]+[0.]*(MAX_ELEMENTS-len(scene['elements']))
        self.draw('cards')
        return self.output.read(components=3,alignment=1)

    def close(self):
        for source in self.sources.values(): source.close()
        self.ctx.release()


def render(spec,output,width=None,height=None,fps=None,still=None):
    if not shutil.which('ffmpeg'): raise RuntimeError('Install FFmpeg before rendering.')
    output=Path(output).resolve();output.parent.mkdir(parents=True,exist_ok=True)
    renderer=Renderer(spec,width,height,fps)
    try:
        if still is not None:
            Image.frombytes('RGB',(renderer.w,renderer.h),renderer.frame(still)).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(output)
            return output
        cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{renderer.w}x{renderer.h}',
             '-framerate',str(renderer.fps),'-i','-']
        if spec['audio']: cmd+=['-stream_loop','-1','-i',spec['audio']]
        cmd+=['-vf','vflip','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p']
        if spec['audio']: cmd+=['-af',f'afade=t=in:d=0.3,afade=t=out:st={max(0,renderer.duration-.6)}:d=0.6','-c:a','aac','-b:a','192k']
        cmd+=['-t',str(renderer.duration),'-movflags','+faststart',str(output)]
        print(f'{len(spec["scenes"])} scenes / {renderer.duration:.2f}s / {renderer.w}×{renderer.h} / {renderer.fps} fps',flush=True)
        with tempfile.TemporaryFile() as log:
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
            failed=False
            try:
                for i in range(round(renderer.duration*renderer.fps)):
                    proc.stdin.write(renderer.frame(i/renderer.fps))
                    if i%(renderer.fps*2)==0: print(f'Rendered {i/renderer.fps:.0f}s',flush=True)
            except BaseException:
                failed=True
                raise
            finally:
                proc.stdin.close()
                if failed: proc.terminate()
                result=proc.wait()
            if result:
                log.seek(0);raise RuntimeError(log.read().decode(errors='replace')[-2000:])
    finally: renderer.close()
    # Keep the exact normalized spec alongside the film for repeatable edits.
    output.with_suffix('.json').write_text(json.dumps(spec,indent=2,ensure_ascii=False))
    return output


def plan(prompt,assets,model):
    """Optional direct prompt planner. This chat can author the same JSON without an API call."""
    key=os.environ.get('OPENAI_API_KEY')
    if not key: raise ValueError('Direct prompt planning requires OPENAI_API_KEY. Alternatively, ask this chat to write a spec and use the render command; no API key is needed for that workflow.')
    if not model: raise ValueError('Choose a structured-output-capable model with --model or OPENAI_MODEL.')
    schema=json.loads((ROOT/'video.schema.json').read_text())
    instructions=(ROOT/'PROMPT_TO_VIDEO.md').read_text()
    payload={'model':model,'instructions':instructions,'input':f'Brief:\n{prompt}\n\nAvailable local background paths:\n'+json.dumps(assets),
             'text':{'format':{'type':'json_schema','name':'liquid_glass_video','strict':True,'schema':schema}}}
    request=urllib.request.Request('https://api.openai.com/v1/responses',data=json.dumps(payload).encode(),
                                   headers={'Authorization':f'Bearer {key}','Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(request,timeout=120) as response: result=json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'Prompt planner returned HTTP {exc.code}. Check model access, credentials and API billing.') from None
    texts=[part['text'] for item in result.get('output',[]) for part in item.get('content',[]) if part.get('type')=='output_text']
    if result.get('status')!='completed' or not texts:
        raise RuntimeError('Prompt planner did not return a complete video specification.')
    return validate(json.loads(''.join(texts)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('render',help='Render a locally authored or AI-generated JSON specification.')
    p.add_argument('spec',type=Path);p.add_argument('--output',type=Path,default=ROOT/'renders/glass_cards.mp4')
    p.add_argument('--width',type=int);p.add_argument('--height',type=int);p.add_argument('--fps',type=int);p.add_argument('--still',type=float)
    p=sub.add_parser('plan',help='Turn a prompt into JSON using the optional OpenAI API planner.')
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--prompt');group.add_argument('--prompt-file',type=Path)
    p.add_argument('--background',action='append',default=[],help='Local video path to make available to the planner; repeat for multiple clips.')
    p.add_argument('--model',default=os.environ.get('OPENAI_MODEL'))
    p.add_argument('--output',type=Path,default=ROOT/'specs/generated.json')
    p.add_argument('--render',action='store_true',help='Immediately render the generated plan beside the JSON.')
    p=sub.add_parser('validate',help='Check a specification and its local media without rendering.')
    p.add_argument('spec',type=Path)
    args=parser.parse_args()
    try:
        if args.command=='plan':
            assets=[str(Path(path).expanduser().resolve()) for path in args.background]
            if any(not Path(path).is_file() for path in assets): raise ValueError('Every --background must name an existing local file.')
            spec=plan(args.prompt or args.prompt_file.read_text(),assets,args.model)
            allowed=set(assets)|{'city','velvet'}
            if any(scene['background'] not in allowed for scene in spec['scenes']): raise ValueError('Planner selected a background outside the supplied media list.')
            if spec['audio']: raise ValueError('Prompt plans cannot select unsupplied audio. Set audio in a local spec explicitly.')
            args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(spec,indent=2,ensure_ascii=False))
            print(args.output.resolve())
            if args.render: print(render(spec,args.output.with_suffix('.mp4')))
        else:
            spec=validate(json.loads(args.spec.read_text()),args.spec.resolve().parent)
            if args.command=='validate':
                # Typography validation catches overflow as well as malformed parameters.
                for scene in spec['scenes']:
                    size=content_size(spec,scene,spec['width'])
                    for e in scene['elements']: text_layer(e,size)
                print(f'Valid: {len(spec["scenes"])} scenes, {sum(s["duration"] for s in spec["scenes"]):.2f} seconds.')
            else: print(render(spec,args.output,args.width,args.height,args.fps,args.still))
    except (ValueError,RuntimeError,OSError,json.JSONDecodeError) as exc:
        parser.exit(1,f'Error: {exc}\n')


if __name__=='__main__': main()
