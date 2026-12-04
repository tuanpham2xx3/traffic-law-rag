"""Create-only four source-backed structure proposals and nine bounded dispositions."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INDEX = ROOT / 'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1'
AUDIT = ROOT / 'reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1'


def sha(data): return hashlib.sha256(data).hexdigest()
def jb(value): return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
def load(path): return json.loads(path.read_text(encoding='utf-8'))


def compute():
    entries=[json.loads(x) for x in (INDEX/'index.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    for stage in [INDEX,AUDIT]:
        manifest=load(stage/'manifest.json')
        for name,expected in manifest['outputs'].items(): assert sha((stage/name).read_bytes())==expected,(stage,name)
    inputs={}
    for path in [INDEX/'index.jsonl',INDEX/'manifest.json',AUDIT/'manifest.json',AUDIT/'audit.jsonl',AUDIT/'visual-review.json',HERE/'remaining-review.json']:
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    for path in sorted((HERE/'source-images').glob('*.png')):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    outputs={}; repairs=[]; documents={}
    selected=[('TT-17-2026-BXD','Phụ lục II','tt17-geometry'),('TT-19-2026-BXD','Phụ lục số 05','tt19-figures'),('TT-17-2026-BXD','Phụ lục VIII','tt17-input-grid'),('TT-19-2026-BXD','Phụ lục số 06','tt19-size-header')]
    for instrument,appendix,slug in selected:
        row=next(x for x in entries if x['source_doc']==instrument and x['source_appendix']==appendix)
        source_path=INDEX/row['selected_markdown_binding']['scoped_text_path']
        before=source_path.read_bytes().decode('utf-8'); nl='\r\n' if '\r\n' in before else '\n'
        assert sha(before.encode('utf-8'))==row['selected_markdown_binding']['scoped_text_sha256']
        inputs[source_path.relative_to(ROOT).as_posix()]=sha(source_path.read_bytes())
        pdf_path=ROOT/row['pdf']['path']
        assert sha(pdf_path.read_bytes())==row['pdf']['sha256']
        inputs[pdf_path.relative_to(ROOT).as_posix()]=row['pdf']['sha256']
        changes=[]
        if slug=='tt17-geometry':
            added='''
<!-- derivative_diagram_record: TT17-AppendixII-p12; source pixels linked; no inferred legal condition -->
![Hình bài kiểm tra chữ chi — ảnh trích trực tiếp PDF trang 12](../source-images/TT17-AppendixII-diagram.png)

Nhãn nhìn thấy trong hình: L_CM, B_CM, “3,0m”, “Vạch xuất phát”. Nhãn “3,0m” được giữ nguyên cùng ảnh nguồn. Ánh xạ chính xác hai đầu mút của kích thước này vào một trường dữ liệu hình học chưa được chứng nhận; phần suy luận hình học tiếp tục quarantine.
'''.replace('\n',nl)
            after=before+added
            changes=[{'start':len(before),'end':len(before),'before':'','after':added}]
            status='SOURCE_DIAGRAM_RESTORED_GEOMETRY_BINDING_QUARANTINED'
            evidence={'physical_pages':[12],'source_labels':['L_CM','B_CM','3,0m','Vạch xuất phát'],'parsed_label_value':3.0,'unit':'m','geometry_endpoints_verified':False,'image':'source-images/TT17-AppendixII-diagram.png'}
        elif slug=='tt19-figures':
            after=before
            for caption,image in [('Hình 3.1. Minh họa về xếp hàng rời','TT19-Appendix05-figure3-1.png'),('Hình 3.2. Minh họa mô tả tải dịch chuyển khi xe lên dốc','TT19-Appendix05-figure3-2.png')]:
                assert after.count(caption)==1
                added=f'![{caption} — ảnh nguồn PDF trang 15](../source-images/{image})'+nl+caption
                start=after.index(caption)
                changes.append({'before':caption,'after':added,'locator':'exact unique figure caption','original_source_offset':before.index(caption)})
                after=after.replace(caption,added,1)
            status='SOURCE_FIGURE_GROUPS_RELINKED_CAPTIONS_PRESERVED'
            evidence={'physical_pages':[15],'figure_groups':[
                {'caption':'Hình 3.1. Minh họa về xếp hàng rời','visible_labels':['Xếp không đúng','Xếp đúng'],'image':'source-images/TT19-Appendix05-figure3-1.png'},
                {'caption':'Hình 3.2. Minh họa mô tả tải dịch chuyển khi xe lên dốc','image':'source-images/TT19-Appendix05-figure3-2.png'}],
                'new_normative_inferences':False,'figure_only_inferences_admitted':False}
        elif slug=='tt17-input-grid':
            start=before.index('Dữ liệu đầu vào Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả')
            end=before.index('| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả |',start)
            fragment=before[start:end]
            table='''<!-- source_pdf_pages: 65-66; inherited six-column input header; source group explicitly repeated -->
<!-- tc_page: 66 method: derivative_source_grid -->
| Nhóm dữ liệu | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
|---|---|---|---|---|---|
| Dữ liệu đầu vào | VerifyType | an | 2 | Có | Loại đối soát. Định dạng Mã. Các giá trị: I. Tạo lập dữ liệu; U. Cập nhật dữ liệu |
| Dữ liệu đầu vào | Verify | array | | | Thông tin phiên học |
| Dữ liệu đầu vào | StudentId | an | 50 | Không | Mã học viên |
| Dữ liệu đầu vào | SessionGuid | an | 50 | Không | Mã phiên học |
| Dữ liệu đầu vào | StartTime | an | 20 | Có | Thời gian truyền dữ liệu từ. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Dữ liệu đầu vào | EndTime | an | 20 | Có | Thời gian truyền dữ liệu đến. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |

'''.replace('\n',nl)
            after=before[:start]+table+before[end:]
            changes=[{'start':start,'end':end,'before':fragment,'after':table}]
            status='SIX_COLUMN_INPUT_CONTINUATION_REPRESENTED_SOURCE_BOUND'
            evidence={'physical_pages':[65,66],'header_source_page':65,'continuation_page':66,'grid_columns':6,
                'source_rows':[
                    ['Dữ liệu đầu vào','VerifyType','an','2','Có','Loại đối soát. Định dạng Mã. Các giá trị: I. Tạo lập dữ liệu; U. Cập nhật dữ liệu'],
                    ['Dữ liệu đầu vào','Verify','array','','','Thông tin phiên học'],
                    ['Dữ liệu đầu vào','StudentId','an','50','Không','Mã học viên'],
                    ['Dữ liệu đầu vào','SessionGuid','an','50','Không','Mã phiên học'],
                    ['Dữ liệu đầu vào','StartTime','an','20','Có',"Thời gian truyền dữ liệu từ. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'"],
                    ['Dữ liệu đầu vào','EndTime','an','20','Có',"Thời gian truyền dữ liệu đến. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'"]],
                'blank_cells_preserved':True,'nested_array_membership_inferred':False,
                'unmodified_response_grid_still_unverified':True,'images':['source-images/TT17-p65.png','source-images/TT17-p66.png']}
        else:
            old='''| TT | Cấp kỹ thuật của đường bộ | Kích thước bao ngoài của xe, tổ hợp xe (mét) |
|---|---|---|---|
| | | Chiều cao | Chiều rộng |'''.replace('\n',nl)
            assert before.count(old)==1
            new='''Kích thước bao ngoài của xe, tổ hợp xe (mét):

| TT | Cấp kỹ thuật của đường bộ | Chiều cao | Chiều rộng |
|---|---|---|---|'''.replace('\n',nl)
            after=before.replace(old,new,1)
            changes=[{'start':before.index(old),'end':before.index(old)+len(old),'before':old,'after':new}]
            status='FOUR_LEAF_COLUMN_HEADER_REPRESENTED_BODY_UNCHANGED'
            evidence={'physical_pages':[16],'group_heading':'Kích thước bao ngoài của xe, tổ hợp xe (mét)',
                'leaf_columns':['TT','Cấp kỹ thuật của đường bộ','Chiều cao','Chiều rộng'],
                'source_body_grid':load(AUDIT/'visual-review.json')['tt19_appendix06_table']['rows'],
                'body_rows_unchanged':True,'source_image':str((AUDIT/'review-pages/TT-19-2026-BXD-p0016.png').relative_to(ROOT))}
            inputs[evidence['source_image']]=sha((ROOT/evidence['source_image']).read_bytes())
        outputs['before/'+slug+'.md']=before.encode('utf-8')
        outputs['after/'+slug+'.md']=after.encode('utf-8')
        repairs.append({'repair_id':slug,'edge_id':row['edge_id'],'source_doc':instrument,'source_appendix':appendix,
            'source_pdf':row['pdf'],'source_selected_markdown':row['selected_markdown_binding'],
            'before_path':'before/'+slug+'.md','before_sha256':sha(before.encode('utf-8')),
            'after_path':'after/'+slug+'.md','after_sha256':sha(after.encode('utf-8')),
            'exact_patch_operations':changes,'evidence':evidence,'determination':status,
            'full_appendix_fidelity_certified':False,'relation_closure_complete':False,'train_admitted':False,
            'newline_policy':'inserted text uses original selected Markdown newline style; untouched characters preserved'})
        documents[slug]=(before,after)
    remaining=load(HERE/'remaining-review.json')
    bound=[]
    native_inventory=load(AUDIT/'detected-table-inventory.json')
    for record in remaining['records']:
        entry=next(x for x in entries if x['source_doc']==record['source_doc'] and x['source_appendix']==record['source_appendix'])
        assert [entry['pdf']['start_page'],entry['pdf']['end_page']]==record['pages']
        scope_path=INDEX/entry['selected_markdown_binding']['scoped_text_path']
        inputs[scope_path.relative_to(ROOT).as_posix()]=sha(scope_path.read_bytes())
        md=scope_path.read_text(encoding='utf-8')
        record={**record,'edge_id':entry['edge_id'],'source_pdf':entry['pdf'],
            'selected_markdown_binding':entry['selected_markdown_binding'],'contact_sheet_sha256':sha((HERE/record['image']).read_bytes()),
            'full_content_certified':False,'train_admitted':False}
        if record['source_appendix']=='Phụ lục I' and record['source_doc']=='TT-17-2026-BXD':
            inv=next(x for x in native_inventory if x['edge_id']==entry['edge_id'])
            a={r[0]:r for t in inv['pdf_tables'] for r in t['grid'] if r and re.fullmatch(r'\d+',r[0])}
            b={r['cells'][0]:r['cells'] for t in inv['markdown_tables'] for r in t['rows'] if r['cells'] and re.fullmatch(r'\d+',r['cells'][0])}
            record['row_diagnostic']={'native_unique_ids':len(a),'markdown_gfm_unique_ids':len(b),
                'shared_ids_exact_grid_equal':sum(a[k]==b[k] for k in a.keys()&b.keys()),
                'not_gfm_rows_not_proven_content_absent':sorted(set(a)-set(b),key=int),
                'shared_different_grid_ids':[k for k in sorted(a.keys()&b.keys(),key=int) if a[k]!=b[k]]}
            assert len(a)==120 and len(b)==63
        bound.append(record)
    outputs['repairs.json']=jb(repairs)
    outputs['remaining-nine-dispositions.json']=jb(bound)
    outputs['input-manifest.json']=jb({'inputs':inputs})
    outputs['summary.json']=jb({'schema':'appendix-structure-repair-v1','reviewer':'Codex /root/closure_bxd_audit','provider_calls':0,
        'repair_proposals':4,'source_diagram_geometry_still_quarantined':1,'remaining_operation_reviews':9,
        'remaining_decisions':dict(Counter(x['determination'] for x in bound)),
        'full_appendix_fidelity_certified':0,'train_admitted':0,'C3_complete':False,
        'gate':'PASS_SOURCE_BOUND_REPAIR_PROPOSALS_AND_BOUNDED_REVIEW_ONLY'})
    return outputs


def main():
    outputs=compute()
    outputs['manifest.json']=jb({'schema':'appendix-structure-repair-manifest-v1',
        'builder_sha256':sha(Path(__file__).read_bytes()),'outputs':{name:sha(data) for name,data in outputs.items()}})
    for name,data in outputs.items():
        path=HERE/name
        if path.exists() and path.read_bytes()!=data: raise ValueError('REFUSE_OVERWRITE '+name)
    for name,data in outputs.items():
        path=HERE/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    print(outputs['summary.json'].decode('utf-8'))


if __name__=='__main__':main()
