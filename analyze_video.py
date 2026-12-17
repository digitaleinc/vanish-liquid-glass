"""Extract timestamped video frames and contact sheets for motion reference review."""
import argparse
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('--output',type=Path,default=Path('reference/study'))
    p.add_argument('--fps',type=float,default=2.)
    p.add_argument('--all-frames',action='store_true')
    p.add_argument('--start',type=float,default=0)
    p.add_argument('--duration',type=float)
    p.add_argument('--width',type=int,default=640)
    a=p.parse_args()
    if not a.video.is_file(): p.error('Video does not exist.')
    if a.fps<=0 or a.width<64 or a.start<0 or (a.duration is not None and a.duration<=0): p.error('Use positive fps, width ≥ 64, nonnegative start and positive duration.')
    a.output.mkdir(parents=True,exist_ok=True)
    frames=a.output/'frames'
    if frames.exists() and any(frames.iterdir()): p.error('Choose a new output folder so previous frames are not mixed into the study.')
    frames.mkdir(exist_ok=True)
    metadata=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(a.video)]))
    (a.output/'metadata.json').write_text(json.dumps(metadata,indent=2))
    video=next(s for s in metadata['streams'] if s['codec_type']=='video')
    numerator,denominator=map(int,video['avg_frame_rate'].split('/'))
    rate=numerator/denominator if a.all_frames else a.fps
    vf=f'scale={a.width}:-2'
    if not a.all_frames: vf=f'fps={a.fps},'+vf
    cmd=['ffmpeg','-v','error','-ss',str(a.start),'-i',str(a.video)]
    if a.duration is not None: cmd+=['-t',str(a.duration)]
    cmd+=['-vf',vf,'-fps_mode','passthrough',str(frames/'frame_%06d.jpg')]
    subprocess.run(cmd,check=True)
    files=sorted(frames.glob('*.jpg'))
    if not files: p.error('No frames found in the requested interval.')
    thumb_w=320
    with Image.open(files[0]) as first: thumb_h=round(first.height*thumb_w/first.width)
    manifest=[]
    for start in range(0,len(files),24):
        batch=files[start:start+24]
        sheet=Image.new('RGB',(thumb_w*4,(thumb_h+26)*((len(batch)+3)//4)),'#15181D')
        d=ImageDraw.Draw(sheet)
        for j,path in enumerate(batch):
            seconds=a.start+(start+j+(0 if a.all_frames else .5))/rate
            x=j%4*thumb_w;y=j//4*(thumb_h+26)
            with Image.open(path) as im: sheet.paste(im.resize((thumb_w,thumb_h)),(x,y))
            d.text((x+8,y+thumb_h+5),f'{seconds:.3f} s',fill='white')
            manifest.append({'frame':path.name,'approx_seconds':seconds})
        sheet.save(a.output/f'sheet_{start//24:03d}.jpg')
    (a.output/'frames.json').write_text(json.dumps(manifest,indent=2))
    print(f'{len(files)} frames and {(len(files)+23)//24} contact sheets saved in {a.output.resolve()}')
    if a.all_frames: print('Times are based on average frame rate; variable-frame-rate sources require source timestamps for exact timing.')


if __name__=='__main__':main()
