"""Add immutable byte-level seals for review manifests affected by CRLF writes."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
FOLDERS=['reports/all33-r26-independent-review-v1','reports/all33-r26-independent-review-v2',
         'reports/missing12-circular-relation-review-v1']


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    for folder in FOLDERS:
        directory=ROOT/folder
        output=directory/'byte-manifest.json'
        if output.exists():raise ValueError('immutable_byte_manifest_exists:'+folder)
        original=directory/'manifest.json'
        manifest=json.loads(original.read_text(encoding='utf-8'))
        for row in manifest['inputs']:
            path=Path(row['path'])
            if sha(path)!=row['sha256']:raise ValueError('input_changed:'+str(path))
        files=[]
        for row in manifest['files']:
            path=(directory/row['path']).resolve()
            if not path.is_relative_to(directory.resolve()):raise ValueError('manifest_path_escape')
            files.append({'path':row['path'],'sha256':sha(path),'size_bytes':path.stat().st_size})
        seal={'schema':'review-actual-byte-manifest-v1','files':files,
              'inputs':[{'path':str(original.resolve()),'sha256':sha(original)},
                        {'path':str(Path(__file__).resolve()),'sha256':sha(Path(__file__))}],
              'original_manifest_output_hashes_superseded':True,
              'reason':'Original exporter hashed pre-write LF text; Windows write_text emitted CRLF. This seal hashes actual persisted bytes without changing receipt contents.',
              'receipt_contents_changed':False,'train_admitted':False}
        output.write_text(json.dumps(seal,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
        stored=json.loads(output.read_text(encoding='utf-8'))
        for row in stored['files']:
            if sha(directory/row['path'])!=row['sha256']:raise ValueError('byte_verification_failed')
        print(folder+': actual-byte seal verified, receipt contents unchanged')


if __name__=='__main__':main()
