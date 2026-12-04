"""Export root's actual nearest-fact reading and source-bound focus refinements."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


REFINEMENTS={
 5:('kết nối với các đầu mối giao thông:',', bến xe',
     'Các đầu mối hàng không, cảng biển, cảng đường thủy nội địa và ga đường sắt; không dùng lại ý đô thị/địa bàn/bến xe đã có trong TRAIN'),
 31:('phải có giấy phép lái xe mô tô hạng A',', được Cục',
      'Cán bộ kiểm tra phải đồng thời có GPLX mô tô hạng A và GPLX ô tô; không lặp ý thẻ còn hạn của sát hạch viên TT12'),
 46:('đón, trả hành khách, cán bộ','; vận chuyển không đúng đối tượng',
      'Đón trả khách, cán bộ, công chức, viên chức, công nhân không đúng địa điểm trong hợp đồng; giữ ngoại lệ khoản8, không dùng lại cấm đón tại trụ sở'),
 47:('hoặc làm sai lệch dữ liệu',None,
      'Làm sai lệch dữ liệu thiết bị ghi hình người lái; không lặp yêu cầu xe nào phải lắp thiết bị'),
}

REASONS=[
 'Construction procedure for roadside infrastructure differs from financing sources and general investment policy.',
 'Project composition and shared technical infrastructure differ from social-resource mobilisation.',
 'Physical incompatibility or lack of installation space differs from road circulation permit revocation.',
 'Shared-infrastructure maintenance legal framework differs from the statutory list governing financing.',
 'Broad connectivity claim overlaps R26-001 in part; retain only named air/sea/inland-port/rail endpoints absent from its supplied required fact.',
 'Design-stage facilities and signage planning differ from operational ITS purpose or traffic-information recipients.',
 'Safety appraisal dossier documents differ from training-facility dissolution handover documents.',
 'Bicycle/two-wheel-cycle tunnel conduct differs from accident statements, load warning and enforcement-reward caps.',
 'Conditional equipment violation and monetary sanction differ from pretrip equipment checks and warning lights.',
 'Driver sanction for missing compulsory insurance differs from institutional insurance organisation and accounting.',
 'Monetary sanction for exceeding a still-valid permit differs from permit scope, escort thresholds and application documents.',
 'Cleanup/removal of hazardous-goods symbols after carriage differs from loading, documents and danger awareness.',
 'Penalty on the driver carrying animals/food without required papers differs from the general cargo hirer duty to supply legal papers.',
 'Age-appropriate restraint/seat violation differs from child-bus colour, managers and family duties.',
 'Four-wheel vehicle badge sanction differs from lawful ownership or maximum seating.',
 'Exemption definition and no physical vehicle presentation differ from inspection fee scope and reinspection prices.',
 'Choice of inspection facility nationwide differs from the price of reinspection at another facility.',
 'One dossier and the inspection-exemption portal differ from licensing application channels in nearest facts.',
 'Reissue grounds and no re-presentation differ from reinspection pricing and cross-border permit reissue.',
 'Same-day correction and return of wrong inspection papers differ from same-day reinspection fee.',
 'Lawful origin/technical qualification for vehicle registration differs from the authority collecting registration fees.',
 'Police chief decision for out-of-hours registration differs from ordinary fee collection and licence notice times.',
 'Owner truthfulness/legal responsibility differs from cargo information supplier or auction operator duties.',
 'Two working days for registration differs from the same duration for priority-signal device permits (wave8b-013).',
 'Digital signature or printing/signing a partial-online registration form differs from application-channel enumeration.',
 'Import-origin proof without electronic customs data differs from inspection data sharing and circulation permits.',
 'Paper proof or tax exemption notice when electronic fee data is absent differs from mandatory electronic data fields (amendment-wave-024).',
 'Examination WAN connectivity differs from general training data use and electronic IDP processing.',
 'Examination-room camera security differs from cameras on vehicles or insurance supervision.',
 'Safe local information storage without WAN differs from investigation data and pretrip checks.',
 'Broad licence/card wording partly shares a generic credential requirement; focus only on simultaneous A-motorcycle and automobile categories for recovery-test staff.',
 'Advance notice for recovery examinations differs from auction notice and priority-device licensing duration.',
 'Identity documents for examination attendance differ from accident identification and licence-conversion presentation.',
 'Interpreter for a foreign recovery-test participant differs from foreign-vehicle tourism supervision.',
 'Paper/question-answer examination for illiterate ethnic-minority A1 holders with zero points differs from A1 theory exemption based on an automobile licence.',
 'TT105 deferred examination provisions differ from ND236 foreign-vehicle database commencement; same date alone is not a semantic alias.',
 'Registration venue after plate auction differs from winning, paying, cancelling or extending the auction itself.',
 'Registration venue in a district without communes differs from driver-licence reception venues.',
 'Commune registration authority under the specified TT13 condition differs from fee payers or training institution address.',
 'Neighbour-commune assistance for excess registration load differs from ordinary application reception.',
 'TT51 registration-venue choice differs from auction results, payment or exclusive allocation of a won plate.',
 'Vehicle registration jurisdiction differs from licence application or electronic licence processing at commune police.',
 'Commune jurisdiction and confiscation exceptions differ from general registration fees and inspection scope.',
 'Warning as the administrative sanction plus the commercial-passenger-transport exception differs from the existing front-seat/safety-device duty.',
 'Passenger contract and list infringement differs from evidence of a vehicle hire/service/cooperation contract for transport licensing.',
 'Fixed-premises stopping ban is already in wave8b-007; focus only on the separate contract-specified-location infringement with its supplied exception.',
 'Installation duty partly shares a premise with wave8b-037; focus on distortion of driver-image data as a distinct operative action.',
 'One-off concession value payment for an extension differs from combining a rest stop with commercial services or its charging facilities.',
 'Extension concession term tied to the PPP road contract differs from general rest-stop investment and traffic-information responsibilities.',
 'Investor selection after failed extension negotiations differs from general infrastructure financing or shared commercial investment.',
]


def span(text,start,end):
    if text.count(start)!=1:raise ValueError('refinement_start_not_unique')
    lo=text.index(start)
    hi=text.index(end,lo) if end is not None else len(text)
    if hi<=lo:raise ValueError('empty_refinement')
    return lo,hi,text[lo:hi]


def main():
    parent=ROOT/'reports/missing12-fact-novelty-screen-v1'
    focus_stage=ROOT/'reports/missing12-fact-focus-review-v1'
    for stage in (parent,focus_stage):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    packet=load_jsonl(parent/'review-packet.jsonl')
    original={r['fact_review_id']:r for r in load_jsonl(focus_stage/'fact-focus-receipts.jsonl')}
    if len(packet)!=50 or len(REASONS)!=50:raise ValueError('review_count_mismatch')
    receipts=[];foci=[]
    for i,(row,reason) in enumerate(zip(packet,REASONS),1):
        fact=dict(original[row['fact_review_id']]);refined=None
        if i in REFINEMENTS:
            start,end,focus=REFINEMENTS[i];lo,hi,quote=span(fact['raw_quote'],start,end)
            path=Path(fact['source_md']);text=path.read_bytes().decode('utf-8-sig')
            absolute_lo=fact['char_start']+lo;absolute_hi=fact['char_start']+hi
            if text[absolute_lo:absolute_hi]!=quote:raise ValueError('refinement_not_source_bound')
            refined=dict(char_start=absolute_lo,char_end=absolute_hi,exact_quote=quote,quote_sha256=sha_bytes(quote.encode()))
            fact['reviewed_focus']=focus;fact['narrowed_fact_scope']=refined
        fact.update(nearest_five_fact_reviewed=True,novelty_against_train382_reviewed=False,
                    exhaustive_semantic_novelty_certified=False,authoring_authorized=False)
        foci.append(fact)
        receipts.append(dict(fact_review_id=row['fact_review_id'],unit_id=row['source_unit_id'],
            source_quote_sha256=row['source_quote_sha256'],reviewed_train_ids=[n['id'] for n in row['nearest_train']],
            verdict='NO_CONFIRMED_DUPLICATE_IN_READ_FIVE_FOR_REFINED_FOCUS' if refined else 'NO_CONFIRMED_DUPLICATE_IN_READ_FIVE',
            original_broad_focus_shared_claim=i in REFINEMENTS,refined_scope=refined,reason=reason,
            reviewer='Codex /root',independent_review=False,read_material='250 nearest required-fact records, plus ambiguous query/family context',
            exhaustive_semantic_review=False,authoring_authorized=False,train_admitted=False))
    summary=dict(gate='BOUNDED_NEAREST_FACT_REVIEW_REFINEMENT_COMPLETE_NOT_AUTHORING',fact_foci=50,
        nearest_fact_records_read=250,broad_foci_refined=len(REFINEMENTS),
        exhaustive_semantic_novelty_certified=False,questions_authored=0,authoring_authorized=0,train_admissions=0,
        remaining=['exact atomic fact scope and nested locators for all foci','cross-focus and protected-alias closure',
                   'component split allocation and preflight','independent positive/negative admission reviews'])
    write_stage(ROOT/'reports/missing12-fact-novelty-review-v1',
        {'novelty-review-receipts.jsonl':receipts,'refined-fact-foci.jsonl':foci,'summary.json':summary},
        schema='missing12-root-nearest-fact-reading-v1',
        inputs=[parent/'manifest.json',focus_stage/'manifest.json',Path(__file__)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
