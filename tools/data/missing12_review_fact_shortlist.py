"""Record source-read fact foci, not questions, slots, labels or admissions."""
import json
from pathlib import Path
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


# These source paragraphs were read before selection. A focus narrows the future
# fact review; it is NOT an authored question/answer or a semantic novelty claim.
SELECTIONS=[
 ('au::ab9397116078c955c010893e','ND-165-2024','Thủ tục xây dựng đối với công trình hạ tầng trong phạm vi bảo vệ đường bộ'),
 ('au::482bc6421f2f5f33ecca0cd0','ND-165-2024','Dự án hạ tầng đô thị hoặc khu công nghiệp có thành phần đường bộ và hạ tầng dùng chung'),
 ('au::00ac49e74546ed21dec14f82','ND-165-2024','Không lắp thêm khi công trình dùng chung không phù hợp quy mô, tải trọng hoặc hết vị trí'),
 ('au::a23344f555890f2fbb05f5e4','ND-165-2024','Các nhóm quy định chi phối quản lý, vận hành và bảo trì công trình hạ tầng dùng chung'),
 ('au::7242cda7470a44dae95d51ef','ND-165-2024','Kết nối các đầu mối giao thông trong nội dung tổ chức giao thông ở giai đoạn quy hoạch'),
 ('au::14e49b90d19997265e92e06c','ND-165-2024','Phương án công trình phụ trợ và an toàn giao thông khi lập dự án hoặc thiết kế'),
 ('au::ed5e1b1c26d8582d60dd5b91','ND-165-2024','Thành phần hồ sơ tài liệu phục vụ thẩm tra, thẩm định an toàn giao thông'),
 ('au::a01b48d893b4f81be6ddcbba','ND-168-2024','Các hành vi trong hầm của xe đạp, xe đạp máy và xe thô sơ; cần kèm chủ thể và khoản cha'),
 ('au::fb78363d070251e2a2a6d0b6','ND-168-2024','Mức phạt xe thô sơ thiếu bộ phận cảnh báo hoặc đèn, phản quang thuộc loại bắt buộc'),
 ('au::c4c28e1855b1d54d3f98c755','ND-168-2024','Mức phạt người điều khiển xe máy chuyên dùng không có bảo hiểm bắt buộc'),
 ('au::4f21b2529851d983ec52bf47','ND-168-2024','Chở hàng siêu trường, siêu trọng vượt kích thước giấy phép lưu hành còn giá trị'),
 ('au::a305e0631e535c6433af8df9','ND-168-2024','Không làm sạch hoặc xóa biểu trưng nguy hiểm khi ngừng vận chuyển hàng nguy hiểm'),
 ('au::1df107ae6a49e2b38c672fdf','ND-168-2024','Thiếu giấy tờ bắt buộc khi vận chuyển động vật sống hoặc thực phẩm tươi sống'),
 ('au::06d0884e3afa49a9796f16c4','ND-168-2024','Thiếu dây đai hoặc ghế phù hợp lứa tuổi trên xe chở trẻ em; cần giữ khoản cha và chủ thể'),
 ('au::d92ab19bcc2776677707b263','ND-168-2024','Xe bốn bánh kinh doanh vận tải thiếu hoặc sử dụng phù hiệu không hợp lệ'),
 ('au::2c43b4f8ebb0c40714af24af','TT-47-2024-BGTVT','Khái niệm miễn kiểm định lần đầu và không phải đưa xe đến cơ sở đăng kiểm'),
 ('au::acb56db9b76a7173105e2ccf','TT-47-2024-BGTVT','Được kiểm định hoặc miễn kiểm định lần đầu tại cơ sở đăng kiểm bất kỳ trên cả nước'),
 ('au::5864bf870cef025c848bc52d','TT-47-2024-BGTVT','Số bộ hồ sơ và cách nộp hồ sơ miễn kiểm định lần đầu'),
 ('au::e38fd48df8e61b267ef32b50','TT-47-2024-BGTVT','Các trường hợp cấp lại giấy hoặc tem kiểm định và không phải mang xe đến kiểm tra lại'),
 ('au::f3c404d5824a6a4e35591606','TT-47-2024-BGTVT','Cấp lại giấy hoặc tem kiểm định sai thông tin trong ngày và thu hồi bản sai'),
 ('au::c6871d0dae1b4fa8d9ca1d63','TT-79-2024-BCA','Nguồn gốc hợp pháp và tiêu chuẩn kỹ thuật của xe được đăng ký'),
 ('au::ffc80342fd9ce369504aa193','TT-79-2024-BCA','Tiếp nhận hồ sơ ngoài giờ hoặc ngày nghỉ theo quyết định và thông báo của Giám đốc Công an tỉnh'),
 ('au::232ee7bff1a4c3a78d6f16ae','TT-79-2024-BCA','Trách nhiệm kê khai và chịu trách nhiệm về tính hợp pháp của xe, hồ sơ'),
 ('au::90c57d318d18732914deaa42','TT-79-2024-BCA','Thời hạn cấp mới, đổi hoặc thay đổi chủ xe tính từ khi nhận đủ hồ sơ hợp lệ'),
 ('au::34d3561158bb24b7e1740a86','TT-79-2024-BCA','Kê khai, ký số hoặc in ký giấy khai khi đăng ký trực tuyến một phần'),
 ('au::accb7e0ef5dcae988c288a49','TT-79-2024-BCA','Chứng nhận nguồn gốc xe nhập khẩu khi không có dữ liệu hải quan điện tử'),
 ('au::2709abbbf2f1b61e9904b262','TT-79-2024-BCA','Chứng từ lệ phí trước bạ hoặc thông báo miễn khi chưa có dữ liệu điện tử'),
 ('au::e370f598a100a27b40fbdda6','TT-65-2024-BCA','Máy tính kiểm tra phải kết nối WAN Bộ Công an; cơ sở vật chất kiểm tra'),
 ('au::787059dd9eb171a4d216d69e','TT-65-2024-BCA','Camera giám sát toàn bộ phòng kiểm tra và ngăn truy cập trái phép'),
 ('au::abe16cdc416fef01d9af5b43','TT-65-2024-BCA','Lưu trữ thông tin an toàn khi máy tính nơi kiểm tra chưa kết nối WAN'),
 ('au::46e118ecefe6dae61fa1262f','TT-65-2024-BCA','Điều kiện giấy phép lái xe và thẻ sát hạch viên của cán bộ kiểm tra'),
 ('au::b8fb1cfd13eb7489cde0eec0','TT-65-2024-BCA','Thông báo thời gian địa điểm trước ít nhất hai ngày làm việc; nguồn cũ bị TT105 thay thế, phải ghi phiên bản'),
 ('au::2e88752f8cd23cd69eddd773','TT-105-2026-BCA','Giấy tờ đối chiếu người dự kiểm tra và khai thác căn cước điện tử'),
 ('au::332eb23e8a298ad2139526f6','TT-105-2026-BCA','Người nước ngoài không đọc, viết tiếng Việt sử dụng phiên dịch và yêu cầu dịch đầy đủ'),
 ('au::bc5ce2d12029ec589ebe654e','TT-105-2026-BCA','Kiểm tra riêng hỏi đáp cho người dân tộc thiểu số không đọc viết tiếng Việt, có A1 bị trừ hết điểm'),
 (('TT-105-2026-BCA','6','6',None),'TT-105-2026-BCA','Mốc hiệu lực riêng năm2027 của khoản1–3 Điều6 được thay thế tại Điều1 TT105'),
 ('au::019c1980636912570d9dc36c','TT-13-2025-BCA','Nơi đăng ký biển số trúng đấu giá theo phiên bản TT13, không nhập với thay đổi TT51'),
 ('au::c5b53bd2023e6a495b0642df','TT-13-2025-BCA','Nơi đăng ký xe cho chủ xe ở huyện không có đơn vị hành chính cấp xã theo TT13'),
 ('au::c23c58ec982470040d61dc4d','TT-13-2025-BCA','Thẩm quyền Công an cấp xã đã được phân cấp đăng ký xe mô tô trước hiệu lực TT13'),
 ('au::5fe5aecc1b8f7da97f42b972','TT-13-2025-BCA','Hỗ trợ đăng ký theo cụm khi số lượng xe vượt khả năng đăng ký cấp xã'),
 ('au::a6dd0ff25ba7244f9188f289','TT-51-2025-BCA','Lựa chọn cơ quan đăng ký biển số trúng đấu giá trong tỉnh, thành phố theo TT51'),
 ('au::7f0f007c4d658b055d3eab2d','TT-51-2025-BCA','Quyền chọn Phòng CSGT hoặc Công an cấp xã trong tỉnh, thành phố theo TT51'),
 ('au::61c52b43318c185076ee1a6f','TT-51-2025-BCA','Thẩm quyền cấp xã đăng ký xe và ngoại lệ xe tịch thu, xe khoản1 Điều4 theo TT51'),
 (('ND-238-2026','2','1',None),'ND-238-2026','Cảnh cáo chở trẻ dưới10 tuổi và cao dưới1,35m thiếu thiết bị an toàn, ngoại lệ xe kinh doanh vận tải hành khách'),
 (('ND-238-2026','7','1','a'),'ND-238-2026','Vi phạm hợp đồng vận tải hành khách bằng giấy, danh sách khách và người không có tên'),
 (('ND-238-2026','7','1','b'),'ND-238-2026','Đón trả khách hợp đồng tại địa điểm không đúng; giữ ngoại lệ khoản8 và nhóm đối tượng'),
 (('ND-238-2026','7','1','c'),'ND-238-2026','Xe kinh doanh vận tải hành khách hoặc vận tải nội bộ thiếu thiết bị ghi hình người lái hoặc làm sai dữ liệu'),
 (('ND-241-2026','21','2',None),'ND-241-2026','Nhà đầu tư mở rộng trạm dừng nghỉ nộp giá trị nhận nhượng quyền một lần vào ngân sách'),
 (('ND-241-2026','21','3',None),'ND-241-2026','Thời hạn khai thác phần mở rộng trạm dừng nghỉ đồng bộ hợp đồng cao tốc PPP trong trường hợp quy định'),
 (('ND-241-2026','21','4',None),'ND-241-2026','Chọn nhà đầu tư theo pháp luật lựa chọn nhà đầu tư có sử dụng đất khi các bước đàm phán không thành công'),
]


def main():
    bundle=ROOT/'reports/missing12-source-revision-bundle-v2'
    errors=_verify_stage_manifest(bundle)
    if errors:raise ValueError(errors)
    units=load_jsonl(bundle/'answer-units.jsonl');by_id={u['unit_id']:u for u in units}
    rows=[];pins=set()
    for number,(selector,doc,focus) in enumerate(SELECTIONS,1):
        if isinstance(selector,str):u=by_id[selector]
        else:
            d,a,c,p=selector
            matches=[u for u in units if u['instrument_id']==d and u.get('article')==a and u.get('clause')==c and u.get('point')==p]
            if len(matches)!=1:raise ValueError('ambiguous_fact_scope:'+str(selector))
            u=matches[0]
        if u['instrument_id']!=doc:raise ValueError('wrong_fact_instrument')
        path=Path(u['source_md'])
        if not path.is_absolute():path=ROOT/'data/laws/unified37/v1'/path
        pins.add(path);data=path.read_bytes();text=data.decode('utf-8-sig')
        if sha_bytes(data)!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote']:
            raise ValueError('fact_source_span_changed')
        rows.append(dict(fact_review_id='missing12-fact-focus-'+str(number).zfill(3),unit_id=u['unit_id'],
            instrument_id=doc,source_id=u['source_id'],source_md=str(path),source_sha256=u['source_sha256'],
            char_start=u['char_start'],char_end=u['char_end'],raw_quote=u['raw_quote'],quote_sha256=u['quote_sha256'],
            heading_context=u['heading_context'],inherited_clause_context=u['inherited_clause_context'],
            physical_pages=u['physical_pages'],source_family=u['family'],reviewed_focus=focus,
            review_kind='root_source_paragraph_read_and_focus_selection',
            source_relative_only=True,novelty_against_train382_reviewed=False,
            nested_amendment_locator_certified=False,atomic_quote_scope_certified=False,
            component_split_reviewed=False,authoring_authorized=False,train_admitted=False,
            next_gates=['narrow_exact_atomic_fact_quote','explicit_container_and_quoted_target_locator',
                        'TRAIN382_semantic_novelty','relation_alias_closure','frozen_split_and_allocation']))
    if len(rows)!=50 or len({r['unit_id'] for r in rows})!=50:raise ValueError('shortlist_must_have50_distinct_units')
    counts=dict(Counter(r['instrument_id'] for r in rows))
    if len(counts)!=10:raise ValueError('shortlist_must_cover10_missing_unprotected_instruments')
    summary=dict(gate='SOURCE_READ_FACT_FOCI_NOT_QUESTIONS_OR_SLOTS',fact_foci=50,instruments=10,
        by_instrument=counts,source_span_errors=0,questions_authored=0,authoring_authorized=0,train_admissions=0,
        limits=['Foci select source paragraphs; they are not50 certified atomic facts',
                'No semantic novelty, split, admission or current-law certification'])
    write_stage(ROOT/'reports/missing12-fact-focus-review-v1',
        {'fact-focus-receipts.jsonl':rows,'summary.json':summary},schema='missing12-source-read-fact-foci-v1',
        inputs=[bundle/'manifest.json',Path(__file__),*sorted(pins)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
