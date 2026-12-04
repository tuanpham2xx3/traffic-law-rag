"""Export independent source-relative atomic-scope reading; grants no slots."""
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

# Human semantic reading of the fifty source passages, not generated QA.
CLAIMS = '''Công trình thuộc khoản 1 Điều 19 Luật Đường bộ xây dựng trong phạm vi bảo vệ kết cấu hạ tầng đường bộ phải thực hiện các thủ tục xây dựng tại điểm a khoản 1 Điều 14 theo pháp luật xây dựng.
Dự án hạ tầng đô thị có cả thành phần công trình đường bộ và hạ tầng kỹ thuật sử dụng chung thuộc trường hợp đầu tư kết hợp tại điểm a khoản 1 Điều 15.
Khi công trình hạ tầng kỹ thuật dùng chung không còn vị trí lắp đặt thêm, trường hợp đó được loại trừ khỏi việc bố trí hạ tầng khác vào công trình dùng chung.
Quản lý, vận hành, khai thác, bảo trì công trình hạ tầng kỹ thuật dùng chung phải tuân theo các quy định pháp luật được khoản 1 Điều 19 liệt kê, không chỉ pháp luật đường bộ.
Trong quy hoạch mạng lưới đường bộ, nội dung tổ chức giao thông bao gồm kết nối với cảng hàng không, sân bay, cảng biển, cảng đường thủy nội địa và ga đường sắt.
Ở giai đoạn lập, thẩm định, phê duyệt dự án đầu tư xây dựng, phải xác định phương án bố trí báo hiệu đường bộ và chiếu sáng đường bộ trong nội dung tổ chức giao thông.
Hồ sơ phục vụ thẩm tra, thẩm định an toàn giao thông thuộc khoản 1 Điều 32 bao gồm hồ sơ lập, thẩm định dự án và thiết kế xây dựng công trình đường bộ theo pháp luật xây dựng.
Người điều khiển xe đạp, xe đạp máy, xe thô sơ khác quay đầu trong hầm đường bộ thuộc mức phạt 100.000–200.000 đồng của khoản 1 Điều 9.
Điều khiển xe thô sơ thiếu bộ phận cảnh báo hoặc đèn, phản quang thuộc loại quy định phải có bộ phận đó bị phạt 100.000–200.000 đồng.
Người điều khiển xe máy chuyên dùng không có chứng nhận bảo hiểm bắt buộc trách nhiệm dân sự theo quy định bị phạt 400.000–600.000 đồng.
Người điều khiển ô tô chở hàng siêu trường, siêu trọng có giấy phép lưu hành còn giá trị nhưng kích thước bao ngoài sau xếp hàng vượt giấy phép bị phạt 8–10 triệu đồng.
Người điều khiển ô tô vận chuyển hàng nguy hiểm không làm sạch hoặc không bóc, xóa biểu trưng nguy hiểm khi không tiếp tục vận chuyển loại hàng đó bị phạt 1–2 triệu đồng.
Người điều khiển ô tô vận chuyển động vật sống, thực phẩm tươi sống không mang đủ giấy tờ bắt buộc đối với loại hàng phải có giấy tờ bị phạt 1–2 triệu đồng.
Người điều khiển các xe kinh doanh vận tải chở hoặc kết hợp đưa đón trẻ mầm non, học sinh tiểu học thiếu dây đai hoặc ghế phù hợp lứa tuổi theo điểm b khoản 1 Điều 27 bị phạt 1–2 triệu đồng.
Điều khiển xe chở người hoặc chở hàng bốn bánh có gắn động cơ kinh doanh vận tải với phù hiệu hết giá trị thuộc mức phạt 2–3 triệu đồng.
Miễn kiểm định lần đầu là cơ sở đăng kiểm lập hồ sơ cấp giấy và tem kiểm định mà chủ xe không phải đưa xe đến để kiểm tra, đánh giá.
Kiểm định hoặc miễn kiểm định lần đầu xe cơ giới, xe máy chuyên dùng được thực hiện tại bất kỳ cơ sở đăng kiểm nào trên cả nước; không suy ra kiểm định ngoài cơ sở vô điều kiện.
Chủ xe nộp một bộ hồ sơ theo Điều 5 trực tiếp tại cơ sở đăng kiểm hoặc qua địa chỉ mienkd.vr.org.vn trong trình tự Điều 6.
Cấp lại giấy hoặc tem kiểm định do sai thông tin, hỏng, mất không đòi hỏi chủ xe mang xe đến kiểm tra, đánh giá lại.
Khi giấy hoặc tem kiểm định sai thông tin, cơ sở đăng kiểm cấp lại trong ngày nhận hồ sơ đồng thời thu lại giấy, tem sai.
Xe cơ giới, xe máy chuyên dùng có nguồn gốc hợp pháp và bảo đảm tiêu chuẩn an toàn kỹ thuật, môi trường được đăng ký, cấp biển số theo TT79.
Khi cần thiết, Giám đốc Công an cấp tỉnh quyết định và công khai việc tiếp nhận đăng ký xe ngoài giờ, ngày nghỉ, ngày lễ.
Chủ xe phải kê khai trung thực, đầy đủ, chính xác thông tin đăng ký và chịu trách nhiệm trước pháp luật về tính hợp pháp của xe và hồ sơ xe.
Cấp mới, cấp do thay đổi chủ hoặc đổi chứng nhận đăng ký xe không quá hai ngày làm việc từ khi nhận đủ hồ sơ hợp lệ.
Đăng ký trực tuyến một phần khi không có ký số: chủ xe in giấy khai từ cổng dịch vụ công, ký, ghi rõ họ tên và đóng dấu nếu là cơ quan, tổ chức.
Xe nhập khẩu theo hợp đồng thương mại không có dữ liệu hải quan điện tử dùng tờ khai nguồn gốc xe nhập khẩu theo quy định làm chứng nhận nguồn gốc.
Xe được miễn lệ phí trước bạ mà chưa có dữ liệu điện tử phải có thông báo của cơ quan thuế chứa thông tin miễn lệ phí trước bạ.
Máy tính cho người dự kiểm tra kiến thức pháp luật sử dụng phải kết nối WAN Bộ Công an đến máy chủ tại Cục Cảnh sát giao thông theo điểm a khoản 1 Điều 5.
Hệ thống camera giám sát phòng kiểm tra phải bảo đảm bảo mật và ngăn truy cập trái phép từ bên ngoài.
Khi máy tính nơi kiểm tra chưa kết nối WAN theo điểm a khoản 1 Điều 5, cơ quan kiểm tra sử dụng thiết bị lưu trữ bảo đảm an ninh, an toàn để lưu thông tin người dự kiểm tra.
Cán bộ được giao kiểm tra kiến thức pháp luật phải đồng thời có giấy phép mô tô hạng A và giấy phép lái xe ô tô; đây chỉ là hai điều kiện trong khoản 2 Điều 5.
Theo bản TT65 được chọn, sau khi nhận đủ hồ sơ hợp lệ cơ quan kiểm tra báo thời gian, địa điểm qua email hoặc tin nhắn ghi trong đơn trước ngày kiểm tra ít nhất hai ngày làm việc.
Theo khoản 5 Điều 7 được TT105 thay thế, thông tin căn cước điện tử hoặc hệ thống định danh qua ứng dụng định danh quốc gia được khai thác để đối chiếu với đơn người dự kiểm tra.
Theo khoản 7 Điều 7 được TT105 thay thế, người dự kiểm tra nước ngoài không biết đọc, viết tiếng Việt sử dụng phiên dịch do cơ quan kiểm tra thuê hoặc tự thuê.
Theo khoản 8 Điều 7 được TT105 thay thế, người dân tộc thiểu số không biết đọc, viết tiếng Việt có A1 bị trừ hết điểm được kiểm tra riêng hỏi đáp, trắc nghiệm trên giấy theo điều kiện nguồn.
Khoản 1, 2, 3 Điều 6 được Điều 1 TT105 sửa đổi về nội dung, phương pháp, thời gian, đề và kết quả kiểm tra có hiệu lực riêng từ 01/07/2027.
Theo bản TT13, người trúng đấu giá biển số ô tô, mô tô, xe gắn máy lựa chọn giữa Phòng CSGT nơi trụ sở, cư trú và Phòng CSGT quản lý biển trúng đấu giá.
Theo bản TT13, chủ xe ở huyện không có đơn vị hành chính cấp xã được chọn Phòng CSGT hoặc Đồn Công an được giao đăng ký xe.
Theo bản TT13, Công an cấp xã đã được phân cấp đăng ký mô tô trước hiệu lực TT13 đăng ký các loại xe được điểm a khoản 4 Điều 4 nêu, cho chủ trong nước tại địa phương, trừ khoản 1, 2.
Theo bản TT13, khi lượng xe vượt khả năng cấp xã, việc giao xã liền kề hỗ trợ theo cụm nằm trong quyết định của Giám đốc Công an cấp tỉnh thống nhất với Cục trưởng Cục CSGT, có các điều kiện khoản 5.
Theo bản TT51, nhánh nơi trụ sở, cư trú của người trúng đấu giá mở thành các cơ quan đăng ký trong tỉnh, thành phố; không chỉ Phòng CSGT như bản TT13.
Theo bản TT51, tổ chức, cá nhân trong nước chọn Phòng CSGT hoặc Công an cấp xã trong tỉnh, thành phố theo khoản 4 Điều 4; không còn điều kiện huyện không có xã của bản TT13.
Theo bản TT51, thẩm quyền đăng ký của Công an cấp xã loại trừ xe có nguồn gốc tịch thu và các xe thuộc khoản 1 Điều 4.
Theo khoản 1a Điều 6 được ND238 bổ sung, chở trẻ đồng thời dưới 10 tuổi và thấp dưới 1,35m mà không dùng thiết bị an toàn phù hợp bị cảnh cáo, trừ ô tô kinh doanh vận tải hành khách.
Theo điểm đ khoản 5 Điều 20 được ND238 thay thế, người điều khiển xe vận tải hành khách hợp đồng dùng hợp đồng giấy mà đón, chở người không có tên trong danh sách theo hợp đồng vi phạm điểm này.
Theo điểm g khoản 5 Điều 20 được ND238 thay thế, người điều khiển xe vận chuyển hành khách theo hợp đồng đón, trả nhóm người được nêu sai địa điểm hợp đồng vi phạm, trừ hành vi khoản 8; không dùng nhánh dừng tại trụ sở.
Theo điểm l khoản 5 Điều 20 được ND238 thay thế, làm sai lệch dữ liệu thiết bị ghi nhận hình ảnh người lái trên ô tô là hành vi riêng với không lắp hoặc thiết bị không hoạt động; giữ chủ thể xe kinh doanh vận tải hành khách, xe vận tải nội bộ.
Theo khoản 2 Điều 52a được ND241 bổ sung, nhà đầu tư, doanh nghiệp đang đầu tư, khai thác trạm dừng nghỉ thực hiện mở rộng phải nộp giá trị nhận nhượng quyền theo điểm a khoản 3 Điều 56 một lần vào ngân sách.
Theo khoản 3 Điều 52a được ND241 bổ sung cho cao tốc PPP trong chuỗi đàm phán quy định, thời hạn khai thác phần mở rộng trạm dừng nghỉ bảo đảm đồng bộ thời hạn hợp đồng dự án cao tốc PPP.
Theo khoản 4 Điều 52a được ND241 bổ sung, nếu đàm phán theo khoản 2 và khoản 3 không thành công, cơ quan có thẩm quyền chọn nhà đầu tư phần mở rộng theo pháp luật lựa chọn nhà đầu tư dự án sử dụng đất.'''.splitlines()

def witness(text, lo, hi):
    q=text[lo:hi]
    if not q: raise ValueError('empty witness')
    return dict(char_start=lo,char_end=hi,exact_quote=q,quote_sha256=sha_bytes(q.encode()))

def main():
    stages=[ROOT/'reports'/s for s in ('missing12-fact-novelty-review-v1','missing12-fact-locators-v1','missing12-fact-targets-v1','missing12-source-revision-bundle-v2')]
    for s in stages:
        if errors:=_verify_stage_manifest(s): raise ValueError(errors)
    facts=load_jsonl(stages[0]/'refined-fact-foci.jsonl')
    locs={r['fact_review_id']:r for r in load_jsonl(stages[1]/'fact-locators.jsonl')}
    if len(facts)!=50 or len(CLAIMS)!=50:raise ValueError('count')
    rows=[];sources=set()
    for n,(f,claim) in enumerate(zip(facts,CLAIMS),1):
        p=Path(f['source_md']);sources.add(p); data=p.read_bytes();text=data.decode('utf-8-sig')
        if sha_bytes(data)!=f['source_sha256']:raise ValueError('source_hash')
        if text[f['char_start']:f['char_end']]!=f['raw_quote']:raise ValueError('quote')
        loc=locs[f['fact_review_id']]
        # Keep the complete selected paragraph, including discarded branches, as
        # evidence. The claim description limits the reviewed operative atom.
        evidence=witness(text,f['char_start'],f['char_end'])
        context=witness(text,max(0,f['char_start']-1800),min(len(text),f['char_end']+300))
        linked={37:[41],41:[37],38:[42],42:[38],39:[43],43:[39],32:[33,34,35,36]}.get(n,[])
        rows.append(dict(fact_review_id=f['fact_review_id'],instrument_id=f['instrument_id'],unit_id=f['unit_id'],source_md=str(p),source_sha256=f['source_sha256'],atomic_claim=claim,claim_paragraph_witness=evidence,context_witness=context,locator=loc,reviewer='Codex /root/missing12_atomic_review',review_kind='independent_source_read_relative_to_root_focus_selection',source_relative_scope_assessed=True,atomic_scope_status='GROUNDED_WITH_VERSION_AND_CONTEXT',polarity='warning_sanction' if n==44 else 'monetary_sanction' if 8<=n<=15 else 'normative_or_definition',cross_focus_links=[f'missing12-fact-focus-{i:03}' for i in linked],cross_focus_disposition='KEEP_CONNECTED_VERSION_SPECIFIC_DELTA' if linked else 'NO_SAME_ATOMIC_CLAIM_CONFIRMED_IN_SELECTED50',historical_version_only=n in (32,37,38,39,40),current_law_certified=False,exhaustive_train382_novelty_certified=False,protected_alias_closed=False,relation_closed=False,authoring_authorized=False,train_admitted=False,admission_status='HOLD_RELATION_ALIAS_SPLIT_ALLOCATION',hold_resolution='Carry exact source version and connected target component; complete scoped relation and protected alias closure before split/allocation. No source replacement justified by this atomic read.'))
    summary=dict(status='SOURCE_RELATIVE_ATOMIC_SCOPE_REVIEW_COMPLETE_NOT_AUTHORING_READY',reviewed=50,source_relative_grounded_claims=50,questions=0,authoring_slots=0,admissions=0,full_relation_or_protected_alias_certified=0,exhaustive_train382_novelty_certified=False,cross_version_pairs=[[37,41],[38,42],[39,43]],limits=['Complete source-relative reading, not current-law certification.','Claim descriptions are scoped review propositions, not authored question/answer pairs.','All 50 remain held for relation/alias/split/allocation gates.','037/041 and 038/042 must not count repeated common branches as novel facts.'])
    write_stage(ROOT/'reports/missing12-atomic-review-v1',{'atomic-claim-receipts.jsonl':rows,'summary.json':summary},schema='missing12.atomic-review.v1',inputs=[s/'manifest.json' for s in stages]+sorted(sources)+[Path(__file__)],passed=True)

if __name__=='__main__':main()
