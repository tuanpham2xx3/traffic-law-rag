import json
from pathlib import Path
from tools.data.question_pool_campaign import digest,sha
root=Path('reports/question-pool-independent-positive-audit-v1');drafts=json.loads((root/'repair-wave-v3/drafts.json').read_text(encoding='utf-8'))
for d in drafts:
 id=d['id'];v=d['positive_visible'];fs=d['facts'];new=None
 def fact(text,quote):
  assert quote in v,(id,quote)
  return {'fact':text,'quote':quote}
 if id in ['s500_0252','s500_0095','s500_0372']:
  new=[fact('Cơ sở đăng kiểm cắt góc giấy chứng nhận kiểm định khi phương tiện kiểm định không đạt do khiếm khuyết, hư hỏng quan trọng (MaD).','khiếm khuyết, hư hỏng quan trọng (MaD)'),fact('Cơ sở đăng kiểm cắt góc giấy chứng nhận kiểm định khi phương tiện kiểm định không đạt do khiếm khuyết, hư hỏng nguy hiểm (DD).','khiếm khuyết, hư hỏng nguy hiểm (DD)')]
 elif id in ['s500_0199','s500_0448']:
  new=[fact('Khi trực tiếp phát hiện nguy cơ mất an toàn công trình hoặc bất hợp lý tổ chức giao thông, CSGT xử lý, khắc phục trong phạm vi quản lý.','Xử lý, khắc phục trong phạm vi quản lý'),fact('Trong trường hợp nêu trong câu hỏi, CSGT kiến nghị cơ quan quản lý đường bộ, người quản lý, sử dụng đường bộ xử lý, khắc phục kịp thời.','kiến nghị cơ quan quản lý đường bộ, người quản lý, sử dụng đường bộ xử lý, khắc phục kịp thời')]
 elif id=='s500_0216':new=[fact('Sở Giao thông vận tải công bố cả danh sách cơ sở đăng kiểm và danh sách đăng kiểm viên bị tạm đình chỉ trên Trang thông tin điện tử của Sở Giao thông vận tải.',v[v.index('Công bố trên'):])]
 elif id=='s500_0387':new=[fact('Sở Giao thông vận tải công bố danh sách đăng kiểm viên, nhân viên nghiệp vụ và đăng kiểm viên bị tạm đình chỉ thuộc phạm vi quản lý trên Trang thông tin điện tử của Sở.','danh sách đăng kiểm viên, nhân viên nghiệp vụ, danh sách đăng kiểm viên bị tạm đình chỉ thuộc phạm vi quản lý của Sở Giao thông vận tải.')]
 elif id in ['s500_0210','s500_0282']:new=[fact('Khi bị thu hồi giấy chứng nhận đủ điều kiện hoạt động kiểm định xe cơ giới, cơ sở đăng kiểm nộp lại giấy chứng nhận đó cho Sở Giao thông vận tải.',v[v.index('Nộp lại'):])]
 elif id=='s500_0322':new=[fact('Cơ sở đăng kiểm phải rà soát và gửi báo cáo danh sách xe hết niên hạn sử dụng của năm liền kề trước đó trước ngày15 tháng01 hằng năm.','Trước ngày 15 tháng 01 hằng năm')]
 elif id=='s500_0407':new=[fact('Cơ sở đăng kiểm gửi báo cáo danh sách xe hết niên hạn sử dụng đến Cục Đăng kiểm Việt Nam, Sở Giao thông vận tải và Phòng Cảnh sát giao thông địa phương.','đến Cục Đăng kiểm Việt Nam, Sở Giao thông vận tải và Phòng Cảnh sát giao thông địa phương')]
 elif id=='s500_0408':new=[fact('Khi phát hiện tình huống đột xuất có thể gây mất an toàn cho người, phương tiện tham gia giao thông đường bộ, phải cảnh báo an toàn ngay cho người tham gia giao thông biết.',v[v.index('trường hợp tình huống đột xuất'):])]
 elif id=='s500_0138':new=[fact('Khi phát hiện tình huống được dẫn chiếu tại khoản1, phải kịp thời báo cơ quan Công an nơi gần nhất hoặc cơ quan quản lý đường bộ.',v[v.index('Cơ quan, tổ chức, cá nhân khi'):v.index(';')])]
 elif id=='s500_0018':
  new=[fact('Trường hợp cấp bách được dẫn chiếu tại khoản1 của Điều này.','Trong trường hợp cấp bách theo quy định tại khoản 1 Điều này'),fact('Người chỉ huy trực tiếp CSGT tại hiện trường được đề nghị tổ chức, cá nhân nước ngoài hỗ trợ, giúp đỡ.','đề nghị tổ chức, cá nhân nước ngoài hỗ trợ, giúp đỡ')]
 elif id=='s500_0440':
  new=[fact('Trường hợp cấp bách được dẫn chiếu tại khoản1 của Điều này.','Trong trường hợp cấp bách theo quy định tại khoản 1 Điều này'),fact('Việc hỗ trợ thực hiện nhiệm vụ tuân theo pháp luật Việt Nam và điều ước quốc tế mà Việt Nam là thành viên.','theo quy định của pháp luật Việt Nam và điều ước quốc tế mà nước Cộng hòa xã hội chủ nghĩa Việt Nam là thành viên.')]
 elif id in ['s500_0476','s500_0032']:
  new=[fact('Bộ trưởng Bộ Giao thông vận tải quy định tiêu chuẩn cơ sở đào tạo lái xe mô tô; cơ sở, tổ chức đào tạo cho lực lượng quân đội, công an làm nhiệm vụ quốc phòng, an ninh do Bộ trưởng Bộ Quốc phòng và Bộ trưởng Bộ Công an quy định.',v[v.index('Bộ trưởng Bộ Giao thông'):])]
 elif id=='s500_0465':new=[fact('Ngoại lệ của hoạt động thanh tra đường bộ gồm hoạt động đào tạo, sát hạch, cấp giấy phép lái xe, kiểm định đối với xe của lực lượng Quân đội nhân dân, Công an nhân dân làm nhiệm vụ quốc phòng, an ninh.',v[v.index('trừ hoạt động đào tạo'):])]
 elif id=='s500_0425':new=[fact('Không: hoạt động kiểm định xe của lực lượng Quân đội nhân dân làm nhiệm vụ quốc phòng thuộc trường hợp loại trừ khỏi thanh tra, kiểm tra được nêu.',v[v.index('trừ hoạt động đào tạo'):])]
 elif id=='s500_0478':new=[fact('Trong tình huống được nêu trong câu hỏi, CSGT được tạm thời đình chỉ hoạt động giao thông tuyến đường khi cần thiết và thấy không bảo đảm trật tự, an toàn giao thông.','Trường hợp cần thiết, thực hiện các biện pháp chỉ huy, điều khiển giao thông đường bộ quy định tại Điều 74 của Luật này hoặc tạm thời đình chỉ hoạt động giao thông tuyến đường nếu thấy không bảo đảm trật tự, an toàn giao thông đường bộ.')]
 elif id=='authoring-wave-manual-02':new=[fact('Có: tổ chức, cá nhân tham gia đấu giá thuộc đối tượng áp dụng được nêu tại Điều2 của Nghị định156/2024/NĐ-CP.','3. Tổ chức, cá nhân tham gia đấu giá.')]
 elif id=='s500_0137':new=[fact('Các phôi giấy chứng nhận và tem đã sản xuất theo các mẫu cũ được liệt kê trong đoạn trích được tiếp tục sử dụng đến hết ngày30 tháng6 năm2025.','được tiếp tục sử dụng đến hết ngày 30 tháng 6 năm 2025.')]
 elif id=='s500_0131':new=[fact('Điều khiển giao thông đường bộ là hoạt động trực tiếp hướng dẫn giao thông đường bộ bảo đảm trật tự, an toàn, thông suốt.','Điều khiển giao thông đường bộ là hoạt động trực tiếp hướng dẫn giao thông đường bộ bảo đảm trật tự, an toàn, thông suốt')]
 elif id=='s500_0373':
  new=[fact('Điều khiển giao thông là trực tiếp hướng dẫn giao thông bảo đảm trật tự, an toàn, thông suốt.','Điều khiển giao thông đường bộ là hoạt động trực tiếp hướng dẫn giao thông đường bộ bảo đảm trật tự, an toàn, thông suốt'),fact('Hoạt động được thực hiện thông qua người điều khiển giao thông.','được thực hiện thông qua người điều khiển giao thông'),fact('Hoạt động gồm thông báo, thực hiện phương án phân luồng giao thông tạm thời.','thông báo, thực hiện phương án phân luồng giao thông tạm thời'),fact('Hoạt động gồm quản lý vận hành, khai thác hệ thống đèn tín hiệu, báo hiệu khác và thiết bị thông minh hỗ trợ chỉ huy, điều khiển giao thông.','quản lý vận hành, khai thác hệ thống đèn tín hiệu giao thông, các báo hiệu đường bộ khác, thiết bị thông minh hỗ trợ chỉ huy, điều khiển giao thông đường bộ.')]
 elif id=='s500_0409':
  new=[fact('Các cơ quan, tổ chức được nêu sử dụng công trình để thu thập, phân tích, đánh giá tác động của tải trọng trục và khối lượng toàn bộ xe đến an toàn công trình, an toàn giao thông.','thu thập, phân tích, đánh giá tác động của tải trọng trục xe, khối lượng toàn bộ của xe đến an toàn công trình, an toàn giao thông đường bộ'),fact('Các cơ quan, tổ chức được nêu sử dụng công trình để phát hiện và xử lý vi phạm theo pháp luật.','phát hiện vi phạm, xử lý theo quy định của pháp luật')]
 if new is not None:d['facts']=new
 # Each retained unchanged fact was independently read against this query; detailed source-clause facts cover requested conditions, not extra duties.
 d['query_fact_alignment_review']={'reviewer':'Codex /root/pool_semantic_worker','checked_all_facts':True,'method':'Read query and every fact; remove unrelated duties/fragments; retain condition/exception context necessary to answer requested scope.','independent_root_review_pending':True}
 d['parent_draft_v3_sha256']=d['draft_sha256'];d['fact_revision_sha256']=digest({'query':d['query'],'facts':d['facts']});d['all_quotes_visible']=all(f['quote'] in v for f in d['facts']);assert d['all_quotes_visible'],id
 d['draft_sha256']=digest({k:v for k,v in d.items() if k!='draft_sha256'})
out=root/'repair-wave-v4';out.mkdir();(out/'drafts.json').write_text(json.dumps(drafts,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'compact-query-facts.json').write_text(json.dumps({'drafts':[{'id':d['id'],'query':d['query'],'facts':d['facts'],'fact_revision_sha256':d['fact_revision_sha256'],'draft_sha256':d['draft_sha256']} for d in drafts],'all47_alignment_reviewed':True,'root_review_pending':True,'source_v3_sha256':sha(root/'repair-wave-v3/drafts.json')},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'drafts':len(drafts),'all_quotes_visible':all(d['all_quotes_visible'] for d in drafts),'changed_facts':sum(d['facts']!=old['facts'] for d,old in zip(drafts,json.loads((root/'repair-wave-v3/drafts.json').read_text(encoding='utf-8'))))}))
