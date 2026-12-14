"""Exercise sample mode without a GPU, a network or changes to the archive."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_batch as batch
from src.io_utils import read, sha


class SampleTests(unittest.TestCase):
    def test_published_inputs(self):
        samples = read(ROOT/'data/public_samples.json')
        inventory = read(ROOT/'baseline/case/inputs/inventory.json')
        listings = {s['listing_id']: s for s in inventory['listings']}
        self.assertEqual(samples['snapshot_revision'], inventory['snapshot_revision'])
        self.assertEqual({r['listing_id']: r['image_count'] for r in samples['records']},
                         {'117692': 4, '120235': 3, '111575': 3})
        for r in samples['records']:
            source = listings[r['listing_id']]
            self.assertEqual(r['title'], source['title'])
            self.assertEqual(r['source_url'], source['source']['url'])
            for key, value in r['nominal_dimensions'].items():
                self.assertEqual(value, source['geometry'][key])
            photos = sorted((ROOT/'data/all'/r['listing_id']).glob('*.jpg'))
            self.assertEqual(len(photos), r['image_count'])
            self.assertEqual([{'path': f.relative_to(ROOT/'data').as_posix(), 'sha256': sha(f)}
                              for f in photos], r['images'])

    def test_full_run_requires_full_manifest(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(batch, 'ROOT', Path(tmp)):
            self.assertRaisesRegex(ValueError, 'full', batch.read_records, True)

    def test_changed_photo_invalidates_cached_success(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(batch, 'preflight'), \
             patch.object(batch, 'reuse_masks', return_value=False), \
             patch.object(batch, 'stage', return_value={'status':'COMPLETE'}) as worker, \
             patch.object(sys, 'argv', ['run_batch.py','--ids','117692','--output',tmp]):
            batch.main()
            summary = Path(tmp)/'batch_summary.json'
            self.assertEqual(read(summary)['records']['117692']['status'], 'COMPLETE_RESEARCH_OUTPUT')
            worker.reset_mock()
            def changed_hash(path):
                return '0'*64 if path == ROOT/'data/all/117692/01.jpg' else sha(path)
            with patch.object(batch, 'sha', side_effect=changed_hash):
                batch.main()
            self.assertEqual(read(summary)['records']['117692']['status'], 'SOURCE_CHANGED')
            self.assertIsNone(read(summary)['records']['117692']['report'])
            worker.assert_not_called()
            batch.main()
            self.assertEqual(read(summary)['records']['117692']['status'], 'COMPLETE_RESEARCH_OUTPUT')
            worker.assert_not_called()

    def test_report_failure_is_not_a_reusable_success(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(batch, 'preflight'), \
             patch.object(batch, 'reuse_masks', return_value=False), \
             patch.object(batch, 'stage', return_value={'status':'COMPLETE'}), \
             patch.object(sys, 'argv', ['run_batch.py','--ids','117692','--output',tmp]):
            def item():
                return read(Path(tmp)/'batch_summary.json')['records']['117692']
            with patch.object(batch.report, 'listing', side_effect=OSError('report unavailable')):
                batch.main()
            self.assertFalse(item()['report'])
            self.assertEqual(item()['status'], 'REPORT_FAILED')
            batch.main()
            self.assertTrue((Path(tmp)/item()['report']).is_file())
            self.assertEqual(item()['status'], 'COMPLETE_RESEARCH_OUTPUT')
