"""Focused integration checks for editable plans and real video-backed rendering."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from liquid_video import ROOT, Renderer, VideoSource, plan, render, text_layer, validate


class LiquidVideoTests(unittest.TestCase):
    def example(self):
        return json.loads((ROOT/'specs/vanish_cards.json').read_text())

    def test_bad_plan_and_unreadable_text_are_rejected(self):
        spec=self.example();spec['scenes'][0]['duration']=-1
        with self.assertRaises(ValueError): validate(spec)
        spec=self.example();spec['scenes'][0]['panel']['cx']=.05
        with self.assertRaises(ValueError): validate(spec)
        spec=self.example();spec['scenes'][0]['background']='missing-test-footage.mp4'
        with self.assertRaises(ValueError): validate(spec)
        spec=validate(self.example())
        element=spec['scenes'][0]['elements'][0]
        element.update(text='This cannot possibly fit '*100,width=.01,height=.01)
        with self.assertRaises(ValueError): text_layer(element,(1000,500))

    def test_prompt_response_is_parsed_without_live_api(self):
        fake={'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps(self.example())}]}]}
        with patch.dict(os.environ,{'OPENAI_API_KEY':'local-mock-only'}), patch('urllib.request.urlopen',return_value=io.BytesIO(json.dumps(fake).encode())) as request:
            result=plan('A Vanish city promo',[],'test-model')
            self.assertEqual(len(result['scenes']),4)
            payload=json.loads(request.call_args.args[0].data)
            self.assertEqual(payload['text']['format']['type'],'json_schema')
            self.assertTrue(payload['text']['format']['strict'])
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(ValueError,'OPENAI_API_KEY'): plan('A promo',[],'test-model')

    def test_continuous_city_and_card_transition(self):
        spec=validate(self.example())
        renderer=Renderer(spec,320,180,30)
        try:
            frames=[np.frombuffer(renderer.frame(t),dtype=np.uint8).astype(float) for t in (4.4667,4.5,4.5333)]
            self.assertGreater(frames[0].mean(),5)
            # A boundary must preserve the previous panel/content before the eased morph begins.
            self.assertLess(np.abs(frames[1]-frames[0]).mean(),5)
            self.assertLess(np.abs(frames[2]-frames[1]).mean(),5)
        finally: renderer.close()

    def test_real_footage_loop_orientation_crossfade_and_audio_export(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            clip=folder/'halves.mp4';green=folder/'green.mp4';audio=folder/'tone.wav'
            def ffmpeg(args):
                subprocess.run(['ffmpeg','-y','-v','error',*args],check=True)
            ffmpeg(['-f','lavfi','-i','color=c=red:s=320x180:r=12:d=1',
                    '-vf','drawbox=x=0:y=0:w=iw:h=ih/2:color=blue:t=fill','-c:v','libx264','-pix_fmt','yuv420p',str(clip)])
            ffmpeg(['-f','lavfi','-i','color=c=green:s=320x180:r=12:d=1','-c:v','libx264',str(green)])
            ffmpeg(['-f','lavfi','-i','sine=frequency=440:duration=0.5',str(audio)])
            scene={'duration':2.,'background':str(clip),'background_start':0,
                   'elements':[{'text':'A clean background','x':.08,'y':.3,'size':.07,'height':.3}]}
            other=json.loads(json.dumps(scene));other['background']=str(green)
            spec=validate({'width':320,'height':180,'fps':12,'transition':.6,'audio':str(audio),'scenes':[scene,other]})
            renderer=Renderer(spec)
            try:
                f=np.frombuffer(renderer.frame(1.5),dtype=np.uint8).reshape(180,320,3)[::-1]
                self.assertGreater(f[5,:,2].mean(),f[5,:,0].mean()+50)
                self.assertGreater(f[-5,:,0].mean(),f[-5,:,2].mean()+50)
                next_frame=np.frombuffer(renderer.frame(3.2),dtype=np.uint8).reshape(180,320,3)
                self.assertGreater(next_frame[5,:,1].mean(),next_frame[5,:,0].mean()+30)
            finally: renderer.close()
            output=render(spec,folder/'integration.mp4')
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output)]))
            self.assertAlmostEqual(float(meta['format']['duration']),4.,places=1)
            self.assertEqual([s['codec_name'] for s in meta['streams']],['h264','aac'])
            subprocess.run(['ffmpeg','-v','error','-i',str(output),'-f','null','-'],check=True)
            self.assertTrue(output.with_suffix('.json').exists())


if __name__=='__main__': unittest.main()
