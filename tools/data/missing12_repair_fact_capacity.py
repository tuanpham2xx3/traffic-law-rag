"""Replace protected-evaluation foci with source-read, relation-bound candidates."""
import json
from pathlib import Path
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


REPLACEMENTS={
 8:('au::86f035d53d12ef1327177a7e','Xe thuộc loại có thiết kế kính chắn gió nhưng thiếu hoặc vỡ không còn tác dụng: mức phạt200.000–400.000đ theo bản nguồn NĐ168',
    'Theo bản nguồn NĐ168, điều khiển xe thuộc loại có thiết kế kính chắn gió nhưng không có hoặc kính vỡ không có tác dụng bị phạt200.000–400.000đ.'),
 9:('au::ab17717a00186ea9909a0e79','Mức phạt2–3triệu đối với người điều khiển mô tô, xe gắn máy thiếu chứng nhận đăng ký hoặc giấy hợp lệ thay thế; giữ đủ điều kiện',
    'Theo bản nguồn NĐ168, hành vi ở điểm a khoản2 Điều14 về chứng nhận đăng ký xe thiếu hoặc hết hiệu lực thuộc mức phạt2–3triệu đồng; phải giữ ngoại lệ bản sao chứng thực kèm giấy biên nhận tổ chức tín dụng giữ bản gốc.'),
 11:('au::fd44bc6b602eba8bdcc4817a','Mức phạt2–4triệu cho hành vi chở đất đá, phế thải hoặc hàng rời thiếu che đậy hoặc vẫn rơi vãi theo bản gốc NĐ168',
     'Theo bản nguồn NĐ168, người điều khiển nhóm ô tô, máy kéo tại Điều17 chở đất đá, phế thải, hàng rời không che đậy hoặc che nhưng vẫn rơi vãi thuộc mức phạt2–4triệu đồng.'),
 12:('au::0e7bf0d437678a22150fb0bc','Cảnh cáo người từ đủ14 đến dưới16 tuổi điều khiển nhóm xe nêu tại khoản1 Điều18 bản nguồn NĐ168',
     'Theo bản nguồn NĐ168, người từ đủ14 đến dưới16 tuổi điều khiển các nhóm xe được khoản1 Điều18 liệt kê bị phạt cảnh cáo.'),
 13:('au::2a89ea6be1e1f7f79570e4ee','Mức phạt100.000–200.000đ cho người lái ô tô vận tải khách không hướng dẫn hành khách đúng vị trí',
     'Theo bản nguồn NĐ168, không hướng dẫn hành khách đứng, nằm, ngồi đúng vị trí quy định trong xe là hành vi bị phạt100.000–200.000đ tại khoản1 Điều20.'),
 14:('au::58355a401b09c49d526ffe4e','Mức phạt800.000–1.000.000đ cho chở hàng vượt trọng tải trên10%đến30%; riêng xe xi téc chất lỏng trên20%đến30%',
     'Theo bản nguồn NĐ168, hành vi chở hàng ở điểm a khoản2 Điều21 vượt trọng tải trên10%đến30%, riêng xe xi téc chở chất lỏng trên20%đến30%, bị phạt800.000–1.000.000đ.'),
 15:('au::d952560087a939fc1fa37f70','Phân biệt mức phạt cá nhân500.000–1.000.000đ và tổ chức1–2triệu khi xếp hàng lên xe vượt ngưỡng điểm a khoản1 Điều26',
     'Theo bản nguồn NĐ168, xếp hàng lên ô tô vượt trọng tải trên10%đến50%, riêng xi téc chất lỏng trên20%đến50%, bị phạt500.000–1.000.000đ với cá nhân và1–2triệu đồng với tổ chức.'),
}


def main():
    parent=ROOT/'reports/missing12-fact-novelty-review-v1'
    bundle=ROOT/'reports/missing12-source-revision-bundle-v2'
    for stage in (parent,bundle):
        if errors:=_verify_stage_manifest(stage):raise ValueError(errors)
    units=load_jsonl(bundle/'answer-units.jsonl');by_id={u['unit_id']:u for u in units}
    facts=load_jsonl(parent/'refined-fact-foci.jsonl');changes=[];pins=set()
    for number,(uid,focus,claim) in REPLACEMENTS.items():
        old=facts[number-1];u=by_id[uid]
        if old['instrument_id']!='ND-168-2024' or u['instrument_id']!='ND-168-2024':raise ValueError('replacement_document_changed')
        path=ROOT/'data/laws/unified37/v1'/u['source_md'];pins.add(path)
        data=path.read_bytes();text=data.decode('utf-8-sig')
        if sha_bytes(data)!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote']:raise ValueError('replacement_source_invalid')
        replacement=dict(fact_review_id=old['fact_review_id'],unit_id=uid,instrument_id=u['instrument_id'],
            source_id=u['source_id'],source_md=str(path),source_sha256=u['source_sha256'],
            char_start=u['char_start'],char_end=u['char_end'],raw_quote=u['raw_quote'],quote_sha256=u['quote_sha256'],
            heading_context=u['heading_context'],inherited_clause_context=u['inherited_clause_context'],
            physical_pages=u['physical_pages'],source_family=u['family'],reviewed_focus=focus,
            reviewed_atomic_claim=claim,review_kind='root_read_source_and_parent_after_baseline_split_audit',
            source_relative_only=True,historical_source_version_required=True,
            novelty_against_train382_reviewed=False,component_split_reviewed=False,
            authoring_authorized=False,train_admitted=False)
        facts[number-1]=replacement
        changes.append(dict(fact_review_id=old['fact_review_id'],old_unit_id=old['unit_id'],old_family=old['source_family'],
            new_unit_id=uid,new_family=u['family'],reason='old_family_in_instrument_level_baseline_TEST_without_training_exposure; new_family_has_real_incoming_ND238_amendment_edge',
            old_source_artifacts_mutated=False,split_override_performed=False))
    if len({f['unit_id'] for f in facts})!=50:raise ValueError('replacement_duplicate_unit')
    summary=dict(gate='SOURCE_REPLACEMENTS_REVIEWED_SPLIT_NOVELTY_PENDING',foci=50,instruments=10,replacements=7,
        split_overrides=0,by_instrument=dict(Counter(f['instrument_id'] for f in facts)),
        authoring_authorized=0,questions_authored=0,train_admissions=0)
    write_stage(ROOT/'reports/missing12-fact-focus-review-v2',
        {'refined-fact-foci.jsonl':facts,'replacement-receipts.jsonl':changes,'summary.json':summary},
        schema='missing12-source-fact-focus-baseline-safe-replacements-v2',
        inputs=[parent/'manifest.json',bundle/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
