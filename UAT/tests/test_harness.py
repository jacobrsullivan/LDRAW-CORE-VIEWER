"""Independent good/bad controls for protected documents, frames, and the run ledger."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from PIL import Image, ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from catalogue import CATALOGUE, ROOT, catalogue, digest, expand, file_hash, read, save, utc
from document_oracle import compare, listed
from frame_oracle import clipped_edges, starter_mask
from interaction import locate_colours, transform_source
from journeys import check_clean_switch, mask_overlap
from review import observe, verify, verify_document, verify_files


class Documents(unittest.TestCase):
    def test_retained_bad_and_good_controls(self):
        evidence=ROOT/"UAT/reports/2026-11-27-coverage"
        original=(evidence/"original.ldr").read_bytes()
        stripped=(evidence/"audit-car.ldr").read_bytes()
        wrong=(evidence/"audit-car.dat").read_bytes()
        settled=(evidence/"settled-car.dat").read_bytes()
        self.assertEqual(original.splitlines().count(b"0 STEP"),63)
        self.assertFalse(compare(original,stripped,"audit-car.ldr")["matches"])
        self.assertFalse(compare(stripped,wrong,"audit-car.dat")["matches"])
        self.assertTrue(compare(stripped,settled,"settled-car.dat")["matches"])
        listing=read(evidence/"dat-control.json")
        self.assertFalse(listed(listing["filename"],listing["picker_after_fresh_open"]))
        self.assertTrue(listed("CAR.ldr",listing["picker_after_fresh_open"]))

    def test_order_metadata_and_numeric_tolerance(self):
        a=(ROOT/"UAT/fixtures/triad.ldr").read_bytes()
        self.assertTrue(compare(a,a.replace(b"triad.ldr",b"copy.ldr").replace(b"\n",b"\r\n").replace(b"-90 ",b"-90.0000005 "),"copy.ldr")["matches"])
        self.assertFalse(compare("0 comment\u2028continued".encode(),b"0 comment\ncontinued")["matches"])
        nested=b"0 Name: A.ldr\n0 FILE sub.ldr\n0 Name: sub.ldr"
        self.assertTrue(compare(nested,nested.replace(b"A.ldr",b"B.ldr"),"B.ldr")["matches"])
        self.assertFalse(compare(nested,nested.replace(b"A.ldr",b"B.ldr").replace(b"0 Name: sub.ldr",b"0 Name: B.ldr"),"B.ldr")["matches"])
        for b in (a.replace(b"0 STEP\n",b"")+b"0 STEP\n",a.replace(b"0 Author: Viewer UAT\n",b""),
                  a.replace(b"0 0 1 3001.dat",b"0 0 -1 3001.dat")):
            with self.subTest(b=b):
                result=compare(a,b)
                self.assertFalse(result["matches"])
                self.assertGreaterEqual(result["line"],1)

    def test_independent_axis_and_same_count(self):
        a,b=[(ROOT/f"UAT/fixtures/equal-{k}.ldr").read_bytes() for k in ("a","b")]
        self.assertFalse(compare(a,b,"equal-b.ldr")["matches"])
        triad=(ROOT/"UAT/fixtures/triad.ldr").read_bytes()
        x=transform_source(triad,"rotate-x",True)
        self.assertIn(b"1 4 -90 10 10 1 0 0 0 0 1 0 -1 0",x)
        self.assertFalse(compare(x,transform_source(triad,"rotate-z",True))["matches"])

    def test_return_capture_rejects_the_retained_car_next_to_starter_source(self):
        evidence = ROOT / "UAT/reports/2026-11-28-full-uat-evidence"
        def mask(name):
            with Image.open(evidence / name) as frame:
                return starter_mask(frame.crop((0, 44, 934, 900)))
        starter = mask("firefox-return-settled.png")
        car = mask("firefox-return-captured.png")
        self.assertGreater(starter.histogram()[255], 55)
        self.assertLess(mask_overlap(starter, car), 0.95)
        self.assertEqual(mask_overlap(starter, starter), 1)

    def test_clipped_frame_missing_part_and_surprise_prompt(self):
        image=Image.new("RGB",(240,200),"white")
        draw=ImageDraw.Draw(image)
        draw.rectangle((80,68,110,89),fill="red")
        draw.rectangle((130,70,158,95),fill="blue")
        self.assertEqual(clipped_edges(image),[])
        padded=Image.new("RGBA",(240,201))
        padded.paste(image,(0,0))
        self.assertEqual(clipped_edges(padded),[])
        ImageDraw.Draw(padded).rectangle((70,195,135,199),fill="black")
        self.assertIn("bottom",clipped_edges(padded))
        self.assertEqual(set(locate_colours(image,["red","blue"])),{"red","blue"})
        draw.line((80,100,150,100),fill="green",width=1)
        with self.assertRaisesRegex(AssertionError,"green"):
            locate_colours(image,["red","blue","green"])
        draw.rectangle((0,50,30,100),fill="black")
        self.assertIn("left",clipped_edges(image))
        check_clean_switch(False,"B")
        with self.assertRaisesRegex(AssertionError,"prompt"):
            check_clean_switch(True,"B")

    def test_saved_bytes_checked_even_with_matching_manifest(self):
        source=b"0 Name: A.ldr\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat"
        copied=source.replace(b"A.ldr",b"B.ldr")
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name,data in {"source.ldr":source,"expected.ldr":source,"original-after.ldr":source,
                              "posted.ldr":copied,"served.ldr":copied,"reopened-source.ldr":copied}.items():
                (folder/name).write_bytes(data)
            save(folder/"comparison.json",{"matches":True})
            save(folder/"write.json",{"status":200,"name":"B.ldr","posted_to":"scenes/B.ldr","original_sha256":digest(source)})
            save(folder/"picker.json",{"name":"B.ldr","options":["A.ldr","B.ldr"]})
            verify_document(folder)
            (folder/"served.ldr").write_bytes(copied.replace(b"3001",b"3003"))
            with self.assertRaisesRegex(ValueError,"document comparison"):
                verify_document(folder)

    def test_invalid_screenshot_with_matching_digest(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"shot.png"
            path.write_bytes(b"truncated")
            with self.assertRaises(OSError):
                verify_files(path.parent,{path.name:file_hash(path)})

    def test_catalogue_and_race_repetitions(self):
        variants=catalogue()
        self.assertEqual(len(expand(variants,"legacy",matrix=True)),32)
        self.assertEqual(len(expand(variants,"commissioning")),124)
        for profile in read(CATALOGUE)["profiles"]:
            ids=[c["id"] for c in expand(variants,profile)]
            self.assertEqual(len(ids),len(set(ids)))


class Ledger(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run=Path(tmp.name)/"bundle"
        self.run.mkdir()
        self.variants=catalogue()
        self.variant=self.variants["startup"]
        fixtures=self.variant["fixtures"]
        harness=["UAT/"+f for f in ("review.py","catalogue.py","run.py","document_oracle.py")]
        for name in fixtures+harness:
            dest=self.run/"snapshot"/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,dest)
        shutil.copyfile(CATALOGUE,self.run/"scenarios.v2.json")
        self.selection={"subset":["startup"],"browser":None,"width":None,"matrix":False}
        self.cells=expand(self.variants,"legacy",**self.selection)
        self.plan={"schema":2,"run":"bundle","profile":"legacy","selection":self.selection,"cells":self.cells,
                   "target_build":"test-build","fixtures":{k:file_hash(ROOT/k) for k in fixtures},
                   "harness":{k:file_hash(ROOT/k) for k in harness},"catalogue_sha256":file_hash(CATALOGUE)}
        self.summary={"schema":2,"run":"bundle","attempts":[]}
        self.commit()
        self.result=self.append()

    def commit(self):
        save(self.run/"plan.json",self.plan)
        self.summary["plan_sha256"]=file_hash(self.run/"plan.json")
        save(self.run/"summary.json",self.summary)

    def append(self):
        ident=uuid4().hex
        folder=self.run/"attempts"/ident
        folder.mkdir(parents=True)
        for role in self.variant["roles"]:
            Image.new("RGB",(10,10),"red").save(folder/role)
        save(folder/"manifest.json",{k:file_hash(folder/k) for k in self.variant["roles"]})
        assets={"index.html":digest(b"candidate")}
        result={"schema":2,"id":ident,"cell":self.cells[0]["id"],"variant":"startup","started":utc(),
                "assertions":self.variant["assertions"],"target_build":"test-build","target":{"assets":assets,
                "digest":digest(json.dumps(assets,sort_keys=True).encode())},"status":"PASS",
                "fixtures":self.plan["fixtures"],"manifest_sha256":file_hash(folder/"manifest.json")}
        save(folder/"result.json",result)
        self.summary["attempts"].append({"id":ident,"cell":result["cell"],"status":"PASS","result_sha256":file_hash(folder/"result.json")})
        self.commit()
        return result

    def test_good_retest_and_strict_subset(self):
        self.assertEqual(verify(self.run)["execution_counts"]["PASS"],1)
        with self.assertRaisesRegex(ValueError,"Subset"):
            verify(self.run,"legacy")
        self.append()
        self.assertEqual(len(verify(self.run)["history"]),2)

    def test_removed_cell_from_both_records(self):
        self.plan["cells"]=[]
        self.summary["attempts"]=[]
        self.commit()
        with self.assertRaisesRegex(ValueError,"independent catalogue"):
            verify(self.run)

    def test_missing_browser(self):
        self.selection["matrix"]=True
        self.commit()
        with self.assertRaisesRegex(ValueError,"independent catalogue"):
            verify(self.run)

    def test_duplicate_attempt(self):
        self.summary["attempts"]*=2
        self.commit()
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            verify(self.run)

    def test_truncated_history(self):
        self.summary["attempts"]=[]
        self.commit()
        report=verify(self.run)
        self.assertEqual(report["counts"]["NOT RUN"],1)
        self.assertFalse(report["satisfied"])
        self.assertEqual(report["interrupted"],[self.result["id"]])

    def test_interruption_then_retry(self):
        ident=uuid4().hex
        save(self.run/"attempts"/ident/"result.json",{"id":ident,"status":"INCOMPLETE","cell":self.cells[0]["id"],"started":utc()})
        self.assertIn(ident,verify(self.run)["interrupted"])
        self.append()
        self.assertEqual(verify(self.run)["recovered_interruptions"],[ident])

    def test_missing_screenshot(self):
        (self.run/"attempts"/self.result["id"]/self.variant["roles"][0]).unlink()
        with self.assertRaisesRegex(ValueError,"missing or damaged"):
            verify(self.run)

    def test_damaged_fixture(self):
        (self.run/"snapshot"/self.variant["fixtures"][0]).write_bytes(b"truncated")
        with self.assertRaisesRegex(ValueError,"missing or damaged"):
            verify(self.run)

    def test_swapped_candidate(self):
        self.plan["target_build"]="different"
        self.commit()
        with self.assertRaisesRegex(ValueError,"Candidate label"):
            verify(self.run)

    def test_stale_observation(self):
        args=argparse.Namespace(verdict="PASS",reviewer="test",build="test-build",note="Reviewed two frames",
                                fingerprint=None,evidence=[],finding=[])
        observe(self.run,self.result["id"],self.variant,args)
        path=next((self.run/"observations").rglob("observation.json"))
        ob=read(path)
        ob["result_sha256"]="0"*64
        save(path,ob)
        with self.assertRaisesRegex(ValueError,"Stale operator"):
            verify(self.run)


if __name__=="__main__":
    unittest.main()
