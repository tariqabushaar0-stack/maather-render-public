import pathlib,tempfile,threading,unittest
from unittest.mock import patch
import ep12_render as m
class ParallelTests(unittest.TestCase):
    def test_isolated_workers_and_exact_segment_order(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)/"project";root.mkdir()
            (root/"source.txt").write_text("immutable")
            (root/"EP12-PACKAGE.json").write_text("{}")
            (root/"seg").mkdir()
            beats=[{"i":i,"f0":(i-1)*90,"f1":i*90} for i in range(1,5)]
            barrier=threading.Barrier(2);seen=set();mu=threading.Lock()
            def encode(cmd,cwd,env,**kw):
                i=int(cmd[-1]);(cwd/"ov").mkdir(exist_ok=True)
                (cwd/"ov/bottom.png").write_text(str(i))
                with mu:
                    first=cwd not in seen;seen.add(cwd)
                if first:barrier.wait(timeout=5)
                self.assertEqual((cwd/"ov/bottom.png").read_text(),str(i))
                (cwd/"seg").mkdir(exist_ok=True)
                (cwd/"seg"/f"b{i:02}.mp4").write_text(str(i))
            def verify(p,n,fp):
                self.assertTrue(p.is_file());self.assertEqual(n,90)
            with patch.object(m.subprocess,"run",side_effect=encode),patch.object(m,"verify_segment",side_effect=verify):
                m.render_beats(root,{"beats":beats},{"files":{"source.txt":"unused"}},"ffmpeg","ffprobe",{},2)
            self.assertEqual(len(seen),2)
            self.assertEqual([p.read_text() for p in sorted((root/"seg").glob("*.mp4"))],["1","2","3","4"])
            self.assertEqual((root/"source.txt").read_text(),"immutable")
            self.assertFalse((root/"ov").exists())
    def test_failure_does_not_commit_segments(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)/"project";root.mkdir();(root/"EP12-PACKAGE.json").write_text("{}");(root/"seg").mkdir()
            beats=[{"i":i,"f0":0,"f1":90} for i in (1,2)]
            with patch.object(m.subprocess,"run",side_effect=RuntimeError("encode failed")):
                with self.assertRaises(RuntimeError):m.render_beats(root,{"beats":beats},{"files":{}},"ffmpeg","ffprobe",{},2)
            self.assertEqual(list((root/"seg").iterdir()),[])
if __name__=="__main__":unittest.main()
