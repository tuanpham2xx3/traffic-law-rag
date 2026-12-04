from pathlib import Path
import json,hashlib
from tools.data.question_pool_campaign import digest,sha,rows
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import capture
from tokenizers import Tokenizer
root=Path.cwd();source=root/'reports/question-pool-new-path-negative-review-v1';out=root/'reports/question-pool-negative-independent-review-v1'
if out.exists():raise FileExistsError(out)
if issues:=verify_manifest(root,source):raise ValueError(issues)
packets=json.loads((source/'packets.json').read_text(encoding='utf8'))
reasons={
'coverage_1d5a59c816795db8':[
'Danh mục dịch vụ hỗ trợ (bến xe, kho bãi, xếp dỡ, thuê xe...) không trao quyền người thuê từ chối xếp hàng khi xe sai thỏa thuận.',
'Thời hạn01 ngày và thủ tục gia hạn lưu hành phương tiện GMS/sổTAD không quy định quyền từ chối xếp hàng của người thuê khi xe sai thỏa thuận.'],
'coverage_2289eb6106698c7b':[
'Bảo lưu kết quả sát hạch cho người vắng/trượt chỉ xử lý chuyển tiếp giấy phép lái xe; không nêu ký điều ước hoặc thỏa thuận quốc tế.',
'Nguyên tắc giao thông an toàn, phòng ngừa vi phạm/tai nạn/ùn tắc không liệt kê các loại văn bản ký trong hợp tác quốc tế.'],
'coverage_59061252bcd15ca6':[
'Bảo lưu kết quả nội dung sát hạch đã đạt không xác định nội dung đào tạo lý thuyết/thực hành hoặc chương trình theo từng hạng GPLX.',
'Đoạn a nêu rõ nội dung đào tạo lý thuyết, mô phỏng và thực hành; đó là hỗ trợ một phần fact về nội dung phải học. Tuy chưa chứng minh trọn nghĩa vụ/chương trình từng hạng, không được gán hỗ trợ0.'],
'coverage_7019616b3be6211a':[
'Các giới hạn chiều dài1,1 lần/20m/10% cho xếp hàng và thiết bị trên rơmoóc không nêu kiểm tra an toàn xe mô tô/gắn máy/thô sơ trước tham gia giao thông.',
'Quyền chỉ huy CSGT huy động người/phương tiện trong cấp bách không phải nghĩa vụ người điều khiển kiểm tra điều kiện an toàn xe trước khi lưu thông.'],
'coverage_7775b4293ef99236':[
'Đoạn về hệ thống quản lý giao thông thông minh nêu mục đích tích hợp dữ liệu và chia sẻ với trung tâm chỉ huy/cơ quan liên quan; không phân loại thông tin cố định/thay đổi của đường cao tốc hoặc xác lập kết nối tới trung tâm điều hành tuyến cao tốc. Khác hệ thống và luồng thông tin nên không trả được thành phần hỏi.',
'Sử dụng xe tai nạn đưa nạn nhân cấp cứu, ghi nhận vị trí/giữ dấu vết và che thi thể không xác định loại thông tin cố định/thay đổi hay kết nối thông tin quản lý cao tốc.'],
'coverage_7b4b19856145726f':[
'Nộp/tiếp nhận hồ sơ giấy phép lưu hành qua cổng dịch vụ công, bưu chính hoặc trung tâm hành chính không quy định địa điểm xây bến xe hay mục đích vận tải hành khách công cộng.',
'Quy tắc xe đưa nạn nhân cấp cứu và bảo toàn hiện trường không xác định đô thị trung tâm hành chính cấp huyện hoặc khu vực khác để xây bến xe.'],
'coverage_8f8c6e21ddc1e5c5':[
'Thẩm quyền Bộ trưởng quy định chương trình đào tạo GPLX không quy định phí sử dụng đường bộ theo đầu xe ô tô là khoản nộp ngân sách.',
'Danh sách dịch vụ hỗ trợ vận tải không nêu khoản thu phí đường bộ qua đầu phương tiện hoặc xác định xe ô tô là đối tượng khoản thu.'],
'coverage_98d7e29531601f6a':[
'Giới hạn chiều dài hàng1,1 lần/20m/10% không xác định cơ sở đăng kiểm tự định giá hoặc trần giá do Bộ trưởng Bộ Xây dựng quyết định.',
'Yêu cầu trạm sạc tại bến/trạm nghỉ và kết hợp đầu tư dịch vụ thương mại không điều chỉnh giá kiểm định/miễn lần đầu hoặc chủ thể quyết định trần giá.'],
'coverage_ac77a6f6c0493fc6':[
'Vị trí xây bãi đỗ và các loại bãi xe tải/khách/xe con không xác định nghĩa vụ lái xe mang đủ giấy tờ khi chở hàng.',
'Đoạn dùng chứng nhận kiểm định làm căn cứ xác định tải trọng thiết kế và chiều cao4,2m của xe thùng hở; không yêu cầu lái xe mang giấy đó hay mang đủ giấy tờ. Nhắc giấy chứng nhận không tự hỗ trợ nghĩa vụ mang theo.'],
'coverage_de86b3698565d80f':[
'Điều tra tai nạn và ghi lời khai người lái/nạn nhân/nhân chứng không định nghĩa ứng dụng công nghệ giao thông thông minh hay các mục tiêu tối ưu/an toàn/thuận tiện/môi trường.',
'Bảo lưu kết quả sát hạch, đăng ký thi và cấp GPLX chuyển tiếp không định nghĩa giao thông thông minh hoặc mục tiêu công nghệ.'],
'coverage_ed5e74e476b02bd8':[
'Nguyên tắc hợp tác quốc tế, tuân thủ điều ước và bảo vệ chủ quyền/lợi ích không xác định nhóm trẻ mầm non, học sinh phổ thông/nghề là đối tượng giáo dục luật giao thông.',
'CSGT huy động người và phương tiện trong cấp bách không quy định đối tượng được giáo dục pháp luật trong các cơ sở giáo dục.'],
's500_0152':[
'Chuyển tiếp bảo lưu kết quả sát hạch không nêu ba nguy cơ cần phòng ngừa: vi phạm, tai nạn, ùn tắc.',
'Nguyên tắc hợp tác quốc tế/độc lập/chủ quyền/lợi ích không liệt kê ba nội dung phòng ngừa của nguyên tắc bảo đảm giao thông.'],
's500_0168':[
'Thủ tục nộp, kiểm tra và bổ sung hồ sơ cấp phép lưu hành không quy định mức giá kiểm định lại ngay trong ngày50%.',
'Danh sách dịch vụ hỗ trợ vận tải không quy định điều kiện kiểm định không đạt hoặc mức thu lại50%.'],
's500_0186':[
'Giới hạn bồi thường tài sản50 triệu đồng/vụ do mô tô/gắn máy gây ra là đơn vị tiền bảo hiểm, không phải diện tích15m² trên01 thiết bị đo.',
'Khoản chênh lệch lương khi kiểm định ngoài giờ/ngày nghỉ không xác định diện tích cơ sở khí thải cố định hay tỷ lệ15m²/thiết bị.'],
's500_0213':[
'Giải quyết hồ sơ giấy phép lưu hành qua các kênh nộp hồ sơ không xác định kiểm định lại ngày/cơ sở khác và mức100% giá kiểm định.',
'Trạm sạc và dịch vụ thương mại tại bến/bãi/trạm nghỉ không nêu giá100% cho kiểm định lại ngày/cơ sở khác.'],
's500_0338':[
'Vị trí và phân loại bãi đỗ xe không nêu xếp hàng gọn, chằng buộc chắc, tránh nguy hiểm, tầm nhìn hoặc che đèn/biển số.',
'Trách nhiệm doanh nghiệp bảo hiểm bồi thường người thứ ba không nêu cách xếp/chằng buộc hàng hoặc các giới hạn an toàn của hàng trên xe máy.'],
's500_0416':[
'Hợp tác quốc tế theo luật/điều ước và bảo vệ chủ quyền không liệt kê nguy cơ vi phạm, tai nạn, ùn tắc phải phòng ngừa.',
'Bảo lưu kết quả sát hạch và cấp GPLX chuyển tiếp không xác lập nội dung phòng ngừa của nguyên tắc giao thông.'],
's500_0441':[
'Mục tiêu hệ thống quản lý giao thông thông minh và chia sẻ dữ liệu không xác định hệ thống luật ngân sách/đầu tư/đầu tư công/PPP/tài sản công điều chỉnh nguồn tài chính hạ tầng.',
'Nghĩa vụ đơn vị bảo trì gửi thông tin giao thông, tai nạn, hư hỏng cho các nơi nhận không quy định nguồn tài chính hoặc các luật điều chỉnh nguồn đó.'],
's500_0454':[
'Khám nghiệm và thu thập dữ liệu điều tra tai nạn không quy định thời điểm người gây tai nạn được rời hiện trường hoặc nơi phải đến trình báo.',
'Huy động người/phương tiện do chỉ huy CSGT trong cấp bách không đặt nghĩa vụ người gây tai nạn ở lại chờ Công an, ngoại lệ sức khỏe hay nơi trình báo sau rời đi.'],
's500_0458':[
'Yêu cầu xếp/chằng buộc hàng trên mô tô/gắn máy/thô sơ không xác định Chính phủ quy định tiêu chuẩn giáo viên hoặc giấy phép đào tạo lái xe.',
'Nghĩa vụ dừng xe, cảnh báo, giữ hiện trường/cứu nạn/báo tin sau tai nạn không quy định thẩm quyền tiêu chuẩn giáo viên và cấp/thu hồi giấy phép đào tạo.'],
's500_0462':[
'Bộ Giáo dục và Bộ Lao động chủ trì lồng ghép luật giao thông trong chương trình giáo dục; Bộ Công an chỉ được nhắc là phối hợp trong việc giáo dục, không chứng minh nhiệm vụ chủ trì đàm phán/ký điều ước quốc tế.',
'Nguyên tắc an toàn giao thông/phòng ngừa vi phạm/tai nạn/ùn tắc không xác định cơ quan chủ trì giúp Chính phủ đàm phán/ký kết quốc tế.'],
's500_0485':[
'Yêu cầu trạm sạc, đầu tư thương mại tại bến/bãi/trạm nghỉ không xác định nơi hệ thống giao thông thông minh kết nối/chia sẻ dữ liệu.',
'Đoạn có nơi nhận trung tâm điều hành tuyến cao tốc/CSGT/người quản lý, nhưng chủ thể gửi là tổ chức bảo trì và dữ liệu là tình trạng cao tốc. Không xác lập kết nối của hệ thống quản lý giao thông thông minh với trung tâm chỉ huy/cơ quan liên quan; không hoán đổi chủ thể/hệ thống để suy ra đáp án.']}
reviews=[]
for packet in packets:
    qid,number=packet['id'].split('::new-negative-draft::');index=int(number)-1
    partial=qid=='coverage_59061252bcd15ca6' and index==1
    reason=reasons[qid][index]
    reviews.append({'id':packet['id'],'query_id':qid,'packet_sha256':digest(packet),'fact_revision_sha256':packet['fact_revision_sha256'],
      'query':packet['query'],'required_facts':packet['required_facts'],'candidate_visible_sha256':hashlib.sha256(packet['candidate_passage_visible'].encode()).hexdigest(),
      'label':'partial' if partial else 'negative','support':'partial' if partial else 'none','supported_fact_indices':[0] if partial else [],
      'uncertain':False,'needs_external_context':False,'per_fact_reviews':[{'fact_index':i,'fact':fact,'support':'partial' if partial else 'none','reason':reason} for i,fact in enumerate(packet['required_facts'])],
      'reason':reason,'reviewer':'Codex /root/pool_source_rebind','method':'manual_read_of_each_query_all_facts_and_actual_visible_candidate_including_visible_heading',
      'review_independence':'Independent semantic review of Gemini verdict; reviewer authored candidate mining and is not independent of mining.',
      'train_admitted':False})
# Replace the one partial candidate using the already read insurance-limit
# source. Its 50-million/VND liability cap cannot support training curriculum.
original=next(p for p in packets if p['id']=='coverage_59061252bcd15ca6::new-negative-draft::2')
source_packet=next(p for p in packets if p['id']=='s500_0186::new-negative-draft::1')
jobs=rows(root/'reports/question-pool-new-path-negative-jobs-v1/negative-draft-jobs.jsonl')
source_job=next(j for j in jobs if j['id']==source_packet['id'])
tokenizer_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
tokenizer=Tokenizer.from_file(str(tokenizer_path));visible=capture(tokenizer,original['query'],source_job['candidate']['passage'])
replacement={**original,'id':'coverage_59061252bcd15ca6::replacement-negative::1','candidate_doc_id':source_packet['candidate_doc_id'],
 'candidate_passage_visible':visible['positive_visible'],'candidate_source_sha256':source_packet['candidate_source_sha256']}
assert replacement['candidate_passage_visible']==source_packet['candidate_passage_visible']
replacement_review={'id':replacement['id'],'query_id':'coverage_59061252bcd15ca6','packet_sha256':digest(replacement),
 'fact_revision_sha256':replacement['fact_revision_sha256'],'label':'negative','support':'none','supported_fact_indices':[],'uncertain':False,'needs_external_context':False,
 'reason':'Đã đọc lại toàn bộ đoạn thay thế: giới hạn trách nhiệm bảo hiểm thiệt hại tài sản50 triệu đồng/vụ cho mô tô/gắn máy không quy định nội dung đào tạo lý thuyết/thực hành hoặc chương trình theo từng hạng GPLX.',
 'per_fact_reviews':[{'fact_index':i,'fact':fact,'support':'none','reason':'Chỉ có giới hạn bồi thường tài sản bằng tiền; không có nghĩa vụ đào tạo hoặc chương trình học.'} for i,fact in enumerate(replacement['required_facts'])],
 'reviewer':'Codex /root/pool_source_rebind','method':'manual_current_query_fact_candidate_review','model_review':None,'train_admitted':False}
inputs={str(p):sha(p) for p in [source/'manifest.json',source/'packets.json',source/'results.json',root/'reports/question-pool-new-path-negative-jobs-v1/negative-draft-jobs.jsonl',tokenizer_path]}
out.mkdir(parents=True)
values={'reviews.json':{'reviews':reviews,'original_model_false_negative_ids':[original['id']],'negative_count':43,'partial_count':1},
 'replacement.json':{'packet':replacement,'candidate_source':source_job['candidate'],'pair_tokens':visible['pair_tokens'],'tokenizer_sha256':sha(tokenizer_path),'review':replacement_review,'replaces_negative_only':original['id'],'original_partial_preserved':True},
 'audit.json':{'manual_original_reviews':44,'original_negative':43,'original_partial':1,'false_negative_model_ids':[original['id']],'replacement_verified_negative':1,'queries_with_two_manual_verified_distinct_negatives_after_replacement':22,'api_calls':0,'train_admitted':False,'semantic_stage_complete':False}}
for name,value in values.items():(out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
(out/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'create_only':True},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(values['audit.json'],indent=2))
