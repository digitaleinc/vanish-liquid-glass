"""VANISH motion study: Python + ModernGL liquid glass + FFmpeg.

Run: .venv/bin/python main.py
Preview: .venv/bin/python main.py --width 960 --height 540 --fps 24 --output renders/preview.mp4
Still: .venv/bin/python main.py --still 7 --output renders/frame.png
"""
from pathlib import Path
import argparse
import shutil
import subprocess
import wave

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DURATION = 18.0
WHITE = '#F2F6F7'
MUTED = '#95A8B8'
CYAN = '#38D9E6'
PURPLE = '#AC86FF'


def font(size, bold=False):
    candidates = [ROOT / 'assets' / ('Bold.ttf' if bold else 'Regular.ttf'),
                  Path('/System/Library/Fonts/Helvetica.ttc'),
                  Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size, index=1 if bold and path.suffix == '.ttc' else 0)
    raise RuntimeError('Add assets/Regular.ttf and assets/Bold.ttf to render on this system.')


def title_layer(scene):
    """Typography authored at 1920x1080; scaled in the GPU at any export size."""
    im = Image.new('RGBA', (1920, 1080))
    d = ImageDraw.Draw(im)

    def text(x, y, value, size, color=WHITE, bold=False):
        d.text((x,y), value, font=font(size,bold), fill=color, stroke_width=0)

    def tracked(x,y,value,size,spacing,color=WHITE):
        f=font(size,True)
        for ch in value:
            d.text((x,y),ch,font=f,fill=color)
            x += d.textlength(ch,font=f)+spacing

    def pill(x,y,label,color):
        width=int(d.textlength(label,font=font(22)))+73
        d.rounded_rectangle((x,y,x+width,y+58),radius=29,fill='#142733',outline=color,width=1)
        d.ellipse((x+21,y+23,x+33,y+35),fill=color)
        text(x+48,y+16,label,22,color)

    tracked(100,65,'VANISH',28,6)
    text(100,105,'HIDE & SEEK / REAL WORLD. REAL FRIENDS.',16,MUTED)
    text(1575,78,'MOTION STUDY / 01',18,MUTED)
    d.line((100,970,1820,970),fill='#35414C',width=1)
    text(100,994,'YOUR CITY. YOUR FRIENDS. YOUR GAME.',18,MUTED)
    text(1580,994,f'0{scene+1} / VANISH',18,MUTED)
    if scene==0:
        tracked(100,270,'GO OUT. PLAY.',21,4,CYAN)
        text(92,330,'Your city.',132,bold=True)
        text(92,472,'Your game.',132,bold=True)
        text(100,666,'Turn your city into the game board.',30,MUTED)
        pill(100,760,'HIDE & SEEK',CYAN)
        text(1280,814,'THE CITY IS IN PLAY',20,CYAN)
        text(1280,850,'Gather your friends. Pick your zone.',20,MUTED)
    elif scene==1:
        tracked(100,270,'01 / THE HIDER',21,4,PURPLE)
        text(92,330,'One team',132,bold=True)
        text(92,472,'vanishes.',132,bold=True)
        text(100,666,'Find your spot. Keep them guessing.',30,MUTED)
        pill(100,760,'OFF THE RADAR',PURPLE)
        text(1300,814,'LOCATION / HIDDEN',20,PURPLE)
        text(1300,850,'Somewhere in your city.',20,MUTED)
    elif scene==2:
        tracked(100,270,'02 / THE SEEKERS',21,4,CYAN)
        text(92,330,'Follow',132,bold=True)
        text(92,472,'the clues.',132,bold=True)
        text(100,666,'Ask questions. Explore. Find your friends.',30,MUTED)
        pill(100,760,'THE HUNT IS ON',CYAN)
        text(1300,814,'CLUE / RECEIVED',20,CYAN)
        text(1300,850,'Every answer brings you closer.',20,MUTED)
    else:
        tracked(100,272,'HIDE. SEEK. REPEAT.',21,4,CYAN)
        tracked(88,368,'VANISH',170,10)
        text(100,588,'Turn your city into the game board.',38)
        text(100,670,'Real-world hide & seek. Together.',28,MUTED)
        pill(100,766,'GET OUT. PLAY.',CYAN)
        text(1300,850,'HIDE & SEEK',22,CYAN)
    return im


def sound(path):
    """Original synthesized ambient pulse, glass chimes and transition swells."""
    sr=48000
    t=np.arange(int(sr*DURATION))/sr
    rng=np.random.default_rng(42)
    audio=np.zeros_like(t)
    for freq in (55,110,164.81,220,277.18):
        audio+=.023*np.sin(2*np.pi*freq*t+.4*np.sin(t*.5))
    for start in np.arange(.5,17.5,.75):
        u=np.maximum(t-start,0)
        audio+=.12*np.sin(2*np.pi*(57*u+2*(1-np.exp(-u*35))))*np.exp(-u*10)*(t>=start)
    for i,start in enumerate((.8,2.3,4.5,6.,9.,10.5,13.5,15.)):
        u=np.maximum(t-start,0)
        f=(659.25,830.61,987.77,1318.51)[i%4]
        audio+=.045*(np.sin(2*np.pi*f*u)+.3*np.sin(2*np.pi*f*2.003*u))*np.exp(-u*2.4)*(t>=start)
    noise=rng.normal(0,1,t.size)
    noise=np.convolve(noise,np.ones(18)/18,mode='same')
    for start in (4.5,9.,13.5):
        audio+=noise*.12*np.exp(-((t-start)/.35)**2)
    audio*=np.minimum(t/1.0,1)*np.minimum((DURATION-t)/1.2,1)
    audio=np.tanh(audio*1.5)*.8
    stereo=np.stack((audio,audio*.96+.008*np.sin(2*np.pi*110*t)*np.sin(t)*np.sin(np.pi*t/DURATION)**2),axis=1)
    with wave.open(str(path),'wb') as wav:
        wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(sr)
        wav.writeframes((np.clip(stereo,-1,1)*32767).astype('<i2').tobytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--width',type=int,default=1920)
    p.add_argument('--height',type=int,default=1080)
    p.add_argument('--fps',type=int,default=30)
    p.add_argument('--output',type=Path,default=ROOT/'renders/vanish_liquid_glass.mp4')
    p.add_argument('--still',type=float)
    args=p.parse_args()
    if min(args.width,args.height,args.fps)<=0 or args.width%2 or args.height%2:
        p.error('Width/height must be positive even numbers; fps must be positive.')
    if args.still is not None and not 0<=args.still<DURATION:
        p.error('--still must be between 0 and 18 seconds (exclusive).')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    ctx=moderngl.create_context(standalone=True)
    prog=ctx.program(vertex_shader='''#version 330
    in vec2 in_pos; void main(){gl_Position=vec4(in_pos,0.,1.);}''',
                     fragment_shader=(ROOT/'shaders/glass.frag').read_text())
    vbo=ctx.buffer(np.array([-1,-1,1,-1,-1,1,1,1],dtype='f4').tobytes())
    vao=ctx.simple_vertex_array(prog,vbo,'in_pos')
    fbo=ctx.simple_framebuffer((args.width,args.height),components=3)
    fbo.use()
    textures=[]
    for i in range(4):
        im=title_layer(i)
        tex=ctx.texture(im.size,4,im.tobytes())
        tex.filter=(moderngl.LINEAR,moderngl.LINEAR)
        tex.repeat_x=tex.repeat_y=False
        textures.append(tex)
    prog['resolution'].value=(args.width,args.height)
    prog['titles'].value=0; prog['previous'].value=1

    def frame(t):
        scene=min(3,int(t/4.5))
        local=t-scene*4.5
        x=min(1.,local/.85)
        ease=x*x*(3-2*x)
        textures[scene].use(0)
        textures[max(0,scene-1)].use(1)
        prog['time'].value=t
        # scene is optional to the optimizer; timing stays on the Python side.
        prog['reveal'].value=ease if scene else 1.
        vao.render(moderngl.TRIANGLE_STRIP)
        return fbo.read(components=3,alignment=1)

    if args.still is not None:
        im=Image.frombytes('RGB',(args.width,args.height),frame(args.still)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        im.save(args.output)
    else:
        if not shutil.which('ffmpeg'):
            raise RuntimeError('FFmpeg is required. On macOS: brew install ffmpeg')
        audio_path=args.output.with_suffix('.wav')
        sound(audio_path)
        cmd=['ffmpeg','-y','-hide_banner','-loglevel','error','-f','rawvideo','-vcodec','rawvideo',
             '-s',f'{args.width}x{args.height}','-pix_fmt','rgb24','-r',str(args.fps),'-i','-',
             '-i',str(audio_path),'-vf','vflip','-c:v','libx264','-preset','medium','-crf','18',
             '-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(args.output)]
        print(f'Rendering {args.width}x{args.height} / {args.fps} fps on {ctx.info["GL_RENDERER"]}',flush=True)
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            for i in range(round(DURATION*args.fps)):
                proc.stdin.write(frame(i/args.fps))
                if i% (args.fps*3)==0:
                    print(f'{i/args.fps:.0f}s / {DURATION:.0f}s',flush=True)
        finally:
            proc.stdin.close()
            result=proc.wait()
        if result:
            raise RuntimeError(f'FFmpeg exited with code {result}')
        audio_path.unlink()
    ctx.release()
    print(args.output.resolve())


if __name__=='__main__':
    main()
