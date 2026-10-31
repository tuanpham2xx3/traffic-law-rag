from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for name, digest in manifest["inputs"].items():
    path = Path(name) if Path(name).is_absolute() else ROOT / name
    assert path.is_file() and sha(path) == digest, f"input hash mismatch: {path}"
for name, digest in manifest["outputs"].items():
    path = HERE / name
    assert path.is_file() and sha(path) == digest, f"output hash mismatch: {path}"

packets = [json.loads(line) for line in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [p for p in packets if p["batch"] in range(61)]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-000-060-review.json").read_text(encoding="utf-8"))
progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
assert review["batches"] == list(range(61))
assert len(selected) == 61
assert len(review["units"]) == len(expected_units) == 387
assert len(review["bodies"]) == len(expected_bodies) == 366
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

unsupported_ids = {"d9a271385a81d893ab285c605ac9951cc5026f44", "d6b759833ce131085769861f282624486ae2cda3", "5e83adc94567f33a4214001daa1e259765923fbf", "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37", "7ce98ab9aeeb1f634b664783e2199e901db964b8"}
full_pdf_quote_ids = set(['0207bfcde1d017a3c5c5702f5655585785530e8b', '0425c358abae5c6491f4cebc286d0dc1b54e1b3f', '099db8cac706a4cdf7a58d1b42a8a8c004056cd0', '0abbe0f1444fc70fe1e681a0c6d4a97ff2575b9a', '0b6ddbd1c04d22d7a8da72b232cac26f2162f340', '0c2ed7a3054552cb193671a8f4787c6462a38991', '0dea6d2ff3325680ab6c16c85c2c658e7cc4b820', '0e94e18acab3623a744c1eef5c52e31320d320dc', '0fb86b7989c2c7934132138dc31b98238fad2e44', '124d62b10bb82a84afe5c2aa483104a37f690790', '1483f81393fd454f5cf4b1f5ca8b992d63c39f02', '1816b70d8040fe14464a9a349a29c33ebe537456', '19e77d3e779bafc50945a72278749829c8364df7', '1b5253f2a996302ae5ee59bee45ba9de97f3d2b0', '1f5dfb0794c04a881ba803a490d255a1c157e036', '1fb3c9d7815add425cf903f68656790f7dd9c524', '245622186f690b38cbdf6dd332cbe1637a8ccfd8', '267bd7b4d84ed7c643be512f687e8ea9f4027631', '27ff30d6d1471bfff2c0a3618768e4854f9df040', '284cd2e18b3c5c3968a818101c1d353d2ed75b12', '2a8d4a2881c2a3681188f03cf149d2c10d199935', '2e2b9dfc1f7e41d8e8cb1a6c686f0c05a5fb7105', '323a6a0fcb7a29733482fce2060d50abda12a1cf', '341f36aee9ef2c638b7211421631278ed4bdd7ac', '3971a5bda43e07435e53debfd9cf42abd45f734e', '3bc3404d1d1ec97731e541c972e1abdabdb209f4', '3d6405ee4ad3835e89559a160dba8bc5c41af124', '40f0438b1a811d07b8e013c0219a127212c666cb', '430ce1c67f821692c17b599fb41c60eb2b4d34d4', '45649f186a257fa7aba10ba5bf3219f49634359b', '48a92ddde63b2674c60d16f6046511ef170df3b4', '4a67976ff71049a9f83eb496947a9c1f87a49107', '4af69cc1d9d128f0a2dd1c168087bf071c6c4d42', '4c37bc3570f3c758b71200405b51fe687791ca83', '4e32a571992a2ae7c2aa96557e2ceb52ec096b6a', '51b368fe04109ea399889059c2199c9ed03b52b5', '52efa3d42380a76c5739001cfae40ea3ad7b4924', '5579dc0f5e343206b78fc253e583ed247909c214', '5630d68feea6812ae789780ec05b86d20a81d326', '5733e613c74b3be08152a10bee7a507674d9a908', '598fa5d6bde82652addc2eac564b5905c4347bef', '5b3989aa7e0c9bd1c736d89f77b2667fbf9238ba', '5d73ba83d05123013b73cea6df5be7b92400180f', '5e7da68e9942eabb8b23b79e1f50e251562a69f2', '6093e13b8322105d3c64367e6a716485f021107a', '670745851cc4a57bfe4071f7013bed5ac517f4ab', '697258992c78c108ce56fa3fa35755c5ff24c6e5', '6d3691095d336bd0ec4caeeaf2f241b52f8ecde3', '6e03db5ee4e0d2a67b0e2c7675ef8710b39d5671', '6eceb9b944df551b3cbe01489295087d43555f70', '706c5d9ac90153880eb3ab785c43b9b00c11a671', '7466a1fc5a2cffc532646fda8abeeae2ae42aaa6', '7a53b328523b7b2cb9868ac8d9436af925610246', '7f07e3e2380c478e16007dc126edfa6e0f47cac0', '7f2b59227e98dba5e551d5f7d90b11619352a56b', '7f8583d25f5ea03b8d93f85cc9ee99a3d01e30f9', '834c307a8f627f4f99168eef59f25ca74a7738cf', '84ac01169ad83b270e1e78ba9d4c02ce0ea91417', '8cc1195ced916efa953844cdb67fa7196465e2c9', '906136f73404a77d6f2e5e87a6b53e1f0d24fce6', '906ba8ba03bb9cf3b816801b7c256a532ff90d04', '908aeebc0568b60607b4f7306b304c015443140e', '9a7c38f1a9e5ec4584dbd6fc16ce37a338a79723', '9b873cd2e461ab4547967c617f814b9ee4e0f9ad', '9d2a395443eb8261ab958f4b5a491fc987fbc270', '9f6145c3e7b5c07e2e118312dd67a473b245fa7c', 'a3f3176e553f1405111df8cd7041d32a2005efa7', 'a6830a6ae09d6f5f4c43f861e0da725f3cd1fbef', 'a749f491f88f7a7aba906f1aa5cf748aa46e64ff', 'a78fe4900bca57e4fb45e8bd1ca91f00ad695714', 'abcdc5a26ea5dcb96388ca6945877c24ac9108b8', 'af767c5d0e72db6518628ddec95c2872acea9406', 'b8f17a4e458ed357bc9dcada27943152cf25876e', 'c4d9d497d176118d724a32c6326aeb30a783f631', 'c83c70766dd7f7ee294280b6ed0961ebca78459b', 'd049a1fed863a0c72ddafc7dc17c524d70b33a76', 'd1428442461305b7dda0f378a138b0fc31d5d707', 'd55bcc4189313c0d90bb0752e2c3d82c02100903', 'dcc6560f18652e7e67f056d1b12c02f49d160052', 'de335d8dcce6c1028d1c777ab4607b8dc25f1d2d', 'de6fa72d1189b366f103bbfa06f6ccd0e03dded8', 'df3038366bd723470b63443d60334ddd22857775', 'dfdd115be7bf8c11308ebf37bbbec207c557001c', 'e60207b25bd7b0338b2ec7aa72e95f12b33edc0f', 'e7cf07d58f4fa07ff3359940b3c03672cb770e77', 'e9c3dc031d641b494d69bf8397fbe97a35bdbfb5', 'ee6d093dc586f309ef4b9993c8a0c910686dddfc', 'f9951ddabe79c5be38ab94cc0986729b025e1780', 'fc30169f3fed2f64c11c9657aae49e923df17da3', 'fd7c907118c839fe68edc44800679e0bae3a3032'])
pdf_checks = {
    "33c24d2a71a122a407b7c147cfe573dd663e04fd": (23, "tấm phản quang"),
    "655f22c79a6b8d939aad6d325380963f81b8bfbf": (33, "Kể từ ngày Nghị định này có hiệu lực thi hành"),
    "82d81dc2998fd03729e218b2e5261c61a3a608b7": (1, "quy định chi tiết Điều 37 và Điều 38"),
    "447778ef435dcd1051aeab6166eb8cc739397e5e": (4, "phải được lập thành văn bản"),
    "6f95ee90dee3f07d6836ec1c47f1c75501f4da9e": (5, "được tính bằng 8% giá khởi điểm"),
    "e08d70ca8e623d795a0a7253f3bff1f234e1fb8c": (5, "10 (mười) nghìn đồng"),
    "d9771bb46ba91c219909be44e90b6317c9786d98": (5, "Bộ trưởng Bộ Công an phê duyệt"),
    "fefae34088ae831fb9282dee543bb64c37dfcbb6": (5, "Danh sách biển số xe đưa ra đấu giá"),
    "4aaf642b77a768fbe4159b056ce8d23ebc8cde89": (5, "Giá khởi điểm, bước giá và tiền đặt trước"),
    "30504db2193ccb3ef1f746f2414cd696cf9f35c6": (5, "Hình thức, phương thức tổ chức đấu giá"),
    "a4b3b0c2acfc9139c47ddc2966823aedad66b214": (5, "Thời gian tổ chức đấu giá"),
    "a8ddce444d419eaa5791ee6a142bcf9216a405a2": (5, "Các nội dung khác có liên quan"),
    "8b2455ebc367d6bc456d70685597aba89787d80c": (5, "trong thời hạn 05 ngày làm việc"),
    "d7a240bb6c7b9793735739fd0ec585847873bc55": (5, "tài khoản thanh toán tiền đặt trước tham gia đấu giá"),
    "1690c3c3c508f00eeafb5bb8ea6a66685e259de5": (5, "Bộ Công an chuyển danh sách biển số xe đưa ra đấu giá"),
    "a3608e98f086ac6b45dbfafb0e8edd0cc37f9cf6": (5, "Cổng Đấu giá tài sản quốc gia"),
    "9093fe132633f63d3413dcccaaa909bf82968dc5": (5, "Quy chế đấu giá được niêm yết"),
    "75aac4ce1033ff3f2a4308bc2e68ec52a98778ef": (6, "ít nhất 30 ngày trước ngày tổ chức phiên đấu giá"),
    "6004b5d46b3474946d2084fe3b91d40f07dbaf53": (6, "công khai số lượng người đăng ký tham gia đấu giá"),
    "2f63ff4c278e75c09b5c05c0c2ae8269a310d0cb": (6, "đăng ký tham gia đấu giá được thực hiện hoàn toàn trên môi trường mạng"),
    "6d450860487dc80055036ed7c464c1932e70aeec": (6, "được cấp một tài khoản truy cập"),
    "b99844d8b2a8136252f9a79df4956964f59f69ec": (6, None),
    "3125d1fc27ed5354165ab570882809805dd08617": (6, None),
    "0c809f2e3f3cb6101b22437ce761a4827fe34070": (6, None),
    "f5b5e9d5f1be9a220d7ed60beccdf19ffe3c9f2c": (6, None),
    "2fad1485c6016f514da100f0398891804848249f": (6, None),
    "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37": (6, None),
    "5ced58edbbc3348a186cafb175074333e7b065ca": (7, None),
    "ad27ee7de9b40e5bd09bc631d8b27cbc972d1aa6": (7, None),
    "8cf0f363dbc863b4e977b1f48bfd7aae1b3e61e0": (7, None),
    "82cd3868a1bd7f43a1cd2f8d5b79074fb12da34f": (7, None),
    "e111b53020b845bb12f9f93fa7c48f320825bf35": (7, None),
    "f50e1775f14406a1cf3557a545984901810be215": (7, None),
    "c4c27168902930451902f134bb6634d3bc995b1b": (7, None),
    "56e6e4bbabd65d0005e19253ec6ee70f8b1e4967": (7, None),
    "c2ddd202b7494185b2238ea9434caed67adabc27": (7, None),
    "020319a5fc285c471b4c27cd84c0dc233d80fa7e": (7, None),
    "35dfc45590a8d24b85e13eec524529fe6a70d543": (7, None),
    "960e984d299357f78a4a2d4a516963d65488f2e9": (7, None),
    "8284b7189a8ee75e139dbe62de699e6c8f1d0e95": (8, None),
    "973698ba4d609c25787de424534f5ad781e89c4a": (8, None),
    "3595c4b90e6e8c76a491566eaac45f0f4cba0a45": (8, None),
    "2ada27c463ee712d7550f74b76863bba1ea832fe": (8, None),
    "842cd9029739d79bff10538eaf80a584c3c8f665": (8, None),
    "b97c26c2e7b518f321765b6c6ea2afce6bcf0675": (8, None),
    "1dbd036750be6970697e71b6d01ba19c02f83d9d": (2, None),
    "a852fa1323014c2180cc194bc19733e90c574a34": (2, None),
    "b30c23d798c55e693b3ff64ebc204cee7b0b5b63": (2, None),
    "2b1de159f6a5dd7842e02d6537dd41de82118c11": (2, None),
    "1638f1802ea2a42663b6a8261182cf4e1344196b": (8, None),
    "5a30d2f345839f20bb127f14ba624d281391068b": (9, None),
    "43f6079fdf59c1fc957f2768c33c07b345cf9441": (9, None),
    "21bc2c5f688f04f4611cefef21ac0e68b6b021d0": (9, None),
    "a9bf836ce6d5232092d778005cf8bb3cf6d8d444": (9, None),
    "73d7706d7248b7f21cd0326c21c28fb02a7fc675": (9, None),
    "3afb21fa3f402336f29c2574ef09792ba524052d": (9, None),
    "7ce98ab9aeeb1f634b664783e2199e901db964b8": (9, None),
    "8670d46d83ead4efdb90b24f955f641e86309d9f": (9, None),
    "2806e5259343cc64771597eb128748544dcae8fd": (9, None),
    "8c60ccd1aee0cd192464e1012a3d0544cda1c2e6": (9, None),
    "a0dcb46ea6b09e2406c2a1c8204f4322803158f9": (9, None),
    "68122d24daf363779af2375f654fbd7294a60830": (9, None),
    "3f5f23d532a5d9f9ef1fc70b5f6414454de95d87": (9, None),
    "e83a2f5cc5740eff23b612907eb254595c3d96f0": (9, None),
    "b0edfb658f8f9bba216039fb5753dcd5faff923f": (9, None),
    "3025cfa3b75c4a8b1c4a8e3f825d062de81ecf5e": (10, None),
    "3e5608bbfcd4e349a1739a412eaa9e7b6fcbc84c": (10, None),
    "e25e41d7d835019fa1383bcd8519ae08cf10baf4": (10, None),
    "54ed89c17adbe164651783fab790fc65687708d9": (10, None),
    "479048ab8166df08c56054fac5591aa91c78a623": (10, None),
    "78a64b915c67c81eb9c5c824968e627f89907491": (11, None),
    "7dbe19c9fb9269ede72cc97252d0be55d35fed84": (11, None),
    "dccc0dd91bb87083ee61472996f55a3a366e6cd6": (11, None),
    "906136f73404a77d6f2e5e87a6b53e1f0d24fce6": (11, None),
    "430ce1c67f821692c17b599fb41c60eb2b4d34d4": (11, None),
    "c83c70766dd7f7ee294280b6ed0961ebca78459b": (11, None),
    "1483f81393fd454f5cf4b1f5ca8b992d63c39f02": (11, None),
    "a6830a6ae09d6f5f4c43f861e0da725f3cd1fbef": (11, None),
    "a78fe4900bca57e4fb45e8bd1ca91f00ad695714": (11, None),
    "124d62b10bb82a84afe5c2aa483104a37f690790": (12, None),
    "6eceb9b944df551b3cbe01489295087d43555f70": (12, None),
    "6d3691095d336bd0ec4caeeaf2f241b52f8ecde3": (12, None),
    "52efa3d42380a76c5739001cfae40ea3ad7b4924": (12, None),
    "0425c358abae5c6491f4cebc286d0dc1b54e1b3f": (12, None),
    "5733e613c74b3be08152a10bee7a507674d9a908": (12, None),
    "2e2b9dfc1f7e41d8e8cb1a6c686f0c05a5fb7105": (12, None),
    "e60207b25bd7b0338b2ec7aa72e95f12b33edc0f": (12, None),
    "0b6ddbd1c04d22d7a8da72b232cac26f2162f340": (13, None),
    "908aeebc0568b60607b4f7306b304c015443140e": (2, None),
    "697258992c78c108ce56fa3fa35755c5ff24c6e5": (2, None),
    "5b3989aa7e0c9bd1c736d89f77b2667fbf9238ba": (2, None),
    "9a7c38f1a9e5ec4584dbd6fc16ce37a338a79723": (2, None),
    "267bd7b4d84ed7c643be512f687e8ea9f4027631": (2, None),
    "5630d68feea6812ae789780ec05b86d20a81d326": (2, None),
    "4c37bc3570f3c758b71200405b51fe687791ca83": (2, None),
    "45649f186a257fa7aba10ba5bf3219f49634359b": (2, None),
    "ee6d093dc586f309ef4b9993c8a0c910686dddfc": (2, None),
    "0e94e18acab3623a744c1eef5c52e31320d320dc": (3, None),
    "099db8cac706a4cdf7a58d1b42a8a8c004056cd0": (3, None),
    "341f36aee9ef2c638b7211421631278ed4bdd7ac": (3, None),
    "48a92ddde63b2674c60d16f6046511ef170df3b4": (3, None),
    "de335d8dcce6c1028d1c777ab4607b8dc25f1d2d": (3, None),
    "e9c3dc031d641b494d69bf8397fbe97a35bdbfb5": (3, None),
    "906ba8ba03bb9cf3b816801b7c256a532ff90d04": (3, None),
    "2a8d4a2881c2a3681188f03cf149d2c10d199935": (3, None),
    "670745851cc4a57bfe4071f7013bed5ac517f4ab": (3, None),
    "0dea6d2ff3325680ab6c16c85c2c658e7cc4b820": (3, None),
    "19e77d3e779bafc50945a72278749829c8364df7": (3, None),
    "284cd2e18b3c5c3968a818101c1d353d2ed75b12": (3, None),
    "51b368fe04109ea399889059c2199c9ed03b52b5": (3, None),
    "c4d9d497d176118d724a32c6326aeb30a783f631": (4, None),
    "fd7c907118c839fe68edc44800679e0bae3a3032": (4, None),
    "1816b70d8040fe14464a9a349a29c33ebe537456": (3, None),
    "0abbe0f1444fc70fe1e681a0c6d4a97ff2575b9a": (3, None),
    "9f6145c3e7b5c07e2e118312dd67a473b245fa7c": (3, None),
    "1fb3c9d7815add425cf903f68656790f7dd9c524": (3, None),
    "5e7da68e9942eabb8b23b79e1f50e251562a69f2": (40, None),
    "f9951ddabe79c5be38ab94cc0986729b025e1780": (40, None),
    "40f0438b1a811d07b8e013c0219a127212c666cb": (41, None),
    "5d73ba83d05123013b73cea6df5be7b92400180f": (41, None),
    "7466a1fc5a2cffc532646fda8abeeae2ae42aaa6": (41, None),
    "245622186f690b38cbdf6dd332cbe1637a8ccfd8": (41, None),
    "4a67976ff71049a9f83eb496947a9c1f87a49107": (41, None),
    "84ac01169ad83b270e1e78ba9d4c02ce0ea91417": (41, None),
    "3d6405ee4ad3835e89559a160dba8bc5c41af124": (41, None),
    "7f2b59227e98dba5e551d5f7d90b11619352a56b": (41, None),
    "1b5253f2a996302ae5ee59bee45ba9de97f3d2b0": (59, None),
    "4af69cc1d9d128f0a2dd1c168087bf071c6c4d42": (59, None),
    "df3038366bd723470b63443d60334ddd22857775": (59, None),
    "0c2ed7a3054552cb193671a8f4787c6462a38991": (59, None),
    "3971a5bda43e07435e53debfd9cf42abd45f734e": (59, None),
    "e7cf07d58f4fa07ff3359940b3c03672cb770e77": (59, None),
    "abcdc5a26ea5dcb96388ca6945877c24ac9108b8": (59, None),
    "6093e13b8322105d3c64367e6a716485f021107a": (73, None),
    "d55bcc4189313c0d90bb0752e2c3d82c02100903": (74, None),
    "706c5d9ac90153880eb3ab785c43b9b00c11a671": (74, None),
    "1f5dfb0794c04a881ba803a490d255a1c157e036": (74, None),
    "fc30169f3fed2f64c11c9657aae49e923df17da3": (74, None),
    "b8f17a4e458ed357bc9dcada27943152cf25876e": (74, None),
    "0207bfcde1d017a3c5c5702f5655585785530e8b": (74, None),
    "598fa5d6bde82652addc2eac564b5905c4347bef": (74, None),
    "dcc6560f18652e7e67f056d1b12c02f49d160052": (74, None),
    "3bc3404d1d1ec97731e541c972e1abdabdb209f4": (74, None),
    "9b873cd2e461ab4547967c617f814b9ee4e0f9ad": (74, None),
    "323a6a0fcb7a29733482fce2060d50abda12a1cf": (74, None),
    "7f07e3e2380c478e16007dc126edfa6e0f47cac0": (74, None),
    "7f8583d25f5ea03b8d93f85cc9ee99a3d01e30f9": (75, None),
    "a749f491f88f7a7aba906f1aa5cf748aa46e64ff": (75, None),
    "5579dc0f5e343206b78fc253e583ed247909c214": (75, None),
    "834c307a8f627f4f99168eef59f25ca74a7738cf": (75, None),
    "dfdd115be7bf8c11308ebf37bbbec207c557001c": (75, None),
    "de6fa72d1189b366f103bbfa06f6ccd0e03dded8": (75, None),
    "af767c5d0e72db6518628ddec95c2872acea9406": (75, None),
    "d049a1fed863a0c72ddafc7dc17c524d70b33a76": (75, None),
    "0fb86b7989c2c7934132138dc31b98238fad2e44": (75, None),
    "4e32a571992a2ae7c2aa96557e2ceb52ec096b6a": (91, None),
    "a3f3176e553f1405111df8cd7041d32a2005efa7": (91, None),
    "d1428442461305b7dda0f378a138b0fc31d5d707": (91, None),
    "6e03db5ee4e0d2a67b0e2c7675ef8710b39d5671": (91, None),
    "27ff30d6d1471bfff2c0a3618768e4854f9df040": (91, None),
    "8cc1195ced916efa953844cdb67fa7196465e2c9": (91, None),
    "9d2a395443eb8261ab958f4b5a491fc987fbc270": (92, None),
    "7a53b328523b7b2cb9868ac8d9436af925610246": (92, None),
}
pdf_checks.update({
    "24677502d2e496c1c7aa2401340eace4730974ac": (92, None),
    "4d91bdd646b227b65f3069186319a050ae7ff1ab": (92, None),
    "1130bc8419507fc3fae2e74ec0aa702b901d0833": (92, None),
    "9aa098575bd052ef179972e61e1b5be4b5b914e5": (5, None),
    "673f52f68507ff8ec4f4bf3df343ef8aac225d02": (5, None),
    "d73ee30848d2effa654918cb115985df22edfafb": (5, None),
    "69cf537aae664231e4ae2d0715ae1e5228286558": (5, None),
    "a21e6f6206cf3142412217f428dbd07ec0910dee": (1, None),
    "6d71bcf4e9ba7ddac24ec0b94a4508146206569b": (1, None),
    "f0260268d1c86f90d1cf21c18d8b4012178b8587": (1, None),
    "fdb6bc8ae5cb0872b6170c26ed038870a91d06a7": (1, None),
    "04738415e6106da2c17aa6740408127c16d8cc57": (2, None),
    "f0e9f3086302e4d8aabb1b2edeee3d002419534a": (2, None),
    "64e0690f38dc4c89ae7a17e8e9cae95fc573e8c3": (2, None),
    "91b3e4ff1963f1cbc4e4ab99efd070d1e47b949f": (2, None),
    "0666cef4c19df3cd0ad67a7eb8074aa19ef3d3c8": (2, None),
})
full_pdf_quote_ids.update({
    "24677502d2e496c1c7aa2401340eace4730974ac",
    "4d91bdd646b227b65f3069186319a050ae7ff1ab",
    "1130bc8419507fc3fae2e74ec0aa702b901d0833",
    "9aa098575bd052ef179972e61e1b5be4b5b914e5",
    "673f52f68507ff8ec4f4bf3df343ef8aac225d02",
    "d73ee30848d2effa654918cb115985df22edfafb",
    "69cf537aae664231e4ae2d0715ae1e5228286558",
    "a21e6f6206cf3142412217f428dbd07ec0910dee",
    "6d71bcf4e9ba7ddac24ec0b94a4508146206569b",
    "f0260268d1c86f90d1cf21c18d8b4012178b8587",
    "fdb6bc8ae5cb0872b6170c26ed038870a91d06a7",
    "04738415e6106da2c17aa6740408127c16d8cc57",
    "f0e9f3086302e4d8aabb1b2edeee3d002419534a",
    "64e0690f38dc4c89ae7a17e8e9cae95fc573e8c3",
    "91b3e4ff1963f1cbc4e4ab99efd070d1e47b949f",
    "0666cef4c19df3cd0ad67a7eb8074aa19ef3d3c8",
})
pdf_checks.update({
    "96caa3fc55a7f453a74f300a737e56fe6efbdfda": (2, None),
    "3baa9e02cf1cebfcae5a2bed3cdac27420aaeab9": (3, None),
    "a320544bce08a8b1185f33a5cfe88cc87a9b551b": (3, None),
    "a41430f390ff08e51c99fc247eaf8b30996e7ebe": (3, None),
    "9253ca11ec4e98bb1001ac0cdbc70c604b4bf258": (3, None),
    "33c7e6f9f8b42457839080de532450d94d55acd8": (3, None),
    "0501c76119430bb8f4b0ef477586d2d73692200c": (3, None),
    "af50dfcb51955cd216dfe0179d0254b09ecc1c08": (3, None),
    "aa63e2509ed7038ccc31340abcf0c1b257d52594": (3, None),
    "b5f7f84decc84ffcd38a2bbedd898e37b03031e0": (3, None),
    "46520f089393ada5add13e93a1af79c42235c14d": (3, None),
    "52f4e42b9b4da30f5999ac3c935fa627eb7513cc": (4, None),
    "790a4c4fe95c4ab1e6ce816043c350fff17a9305": (4, None),
    "f1bf99a1df457d9ab6965f2f5c74c6c6d1fbc6ec": (4, None),
    "9ecc318dbc8f5a89c11923f7031f13803f4b7864": (5, None),
    "70d9b554cad1369781f63969286aefb5aec46cc5": (5, None),
    "4c505adc16fa48d99b8382c5d5b1d531b00f1092": (5, None),
    "feb3b461f967c29aa601a97a620ace3734df7dec": (5, None),
    "9777a3464467fc3c6d687dc199c330851cf1322f": (5, None),
    "843e9d6d830aefae414de5cdb1b566351622f149": (5, None),
    "b8d94310e5f1ba2813a3480813a22b915eb9e89d": (5, None),
    "7f0324512f80896ab310445bf4dda56ebf61a2dc": (5, None),
    "1a377f6728b3c3802aceef410dfa7ee13942f126": (5, None),
    "1223dca84b9f3c75ac9d0ecd30b313f23f22f814": (5, None),
    "1e704b7cbfcb73bd06dc1138e97288347e5bcdf0": (5, None),
    "980d91faee505cadf36c721aed68269d00aceed4": (6, None),
    "ea4fc8606d76091ae32f842fe2b35c29d1cdcdfe": (6, None),
    "b45d0eb5f5ddda5841416bfa709f739419ce3533": (6, None),
    "5541e8e15750979bda07a0739403354b325ca484": (6, None),
    "5d8756e54d5be8f18a8e7d1d0320bc75d068b9f3": (45, None),
    "1049f9d7cca9b9beffd8cdb1c8483af5fcfa534d": (45, None),
    "7ff69676425f370583dcb991da6c198532486eb3": (45, None),
    "8c2b8b8616e3f3ccc44c154a51d8cb3f0c88d3a1": (45, None),
    "532097255d0f5f5eadaf4e0a081689a11e4c39ee": (45, None),
    "461998f343c82b23afea2b2dc79347986208ea53": (4, None),
    "e8ebfa0c3b49401c46b69c1cbd97ed2d13e0dbf1": (4, None),
    "2d8d758dc1114fe81385dab8117138340e5d9d36": (4, None),
    "011d5f6ff85630fe3426b5a990764321df8328bf": (4, None),
    "974eea4f426f81a9de55dbd1f0f541b9c093e85a": (4, None),
    "2df7fda10fffef9a17b1406e34fd044e5a212651": (4, None),
    "13a9445d3e8a9ae3cac2eaa05b2a16c6f477b0c9": (4, None),
    "37654bec4db3b689344bb5f38f0161eead304830": (4, None),
    "dab636c06ae31498f626283c59a39fd35fe6f8d7": (4, None),
    "6588958d81811f314ab9c3f4aca17b4d0e2cf5b7": (4, None),
    "8c387158457db579a01a34f3a21d7fd1678412de": (4, None),
    "66d1d67194ebce770294304c418c2866df4dfc01": (4, None),
})
full_pdf_quote_ids.update({
    "96caa3fc55a7f453a74f300a737e56fe6efbdfda",
    "3baa9e02cf1cebfcae5a2bed3cdac27420aaeab9",
    "a320544bce08a8b1185f33a5cfe88cc87a9b551b",
    "a41430f390ff08e51c99fc247eaf8b30996e7ebe",
    "9253ca11ec4e98bb1001ac0cdbc70c604b4bf258",
    "33c7e6f9f8b42457839080de532450d94d55acd8",
    "0501c76119430bb8f4b0ef477586d2d73692200c",
    "af50dfcb51955cd216dfe0179d0254b09ecc1c08",
    "aa63e2509ed7038ccc31340abcf0c1b257d52594",
    "b5f7f84decc84ffcd38a2bbedd898e37b03031e0",
    "46520f089393ada5add13e93a1af79c42235c14d",
    "52f4e42b9b4da30f5999ac3c935fa627eb7513cc",
    "790a4c4fe95c4ab1e6ce816043c350fff17a9305",
    "f1bf99a1df457d9ab6965f2f5c74c6c6d1fbc6ec",
    "9ecc318dbc8f5a89c11923f7031f13803f4b7864",
    "70d9b554cad1369781f63969286aefb5aec46cc5",
    "4c505adc16fa48d99b8382c5d5b1d531b00f1092",
    "feb3b461f967c29aa601a97a620ace3734df7dec",
    "9777a3464467fc3c6d687dc199c330851cf1322f",
    "843e9d6d830aefae414de5cdb1b566351622f149",
    "b8d94310e5f1ba2813a3480813a22b915eb9e89d",
    "7f0324512f80896ab310445bf4dda56ebf61a2dc",
    "1a377f6728b3c3802aceef410dfa7ee13942f126",
    "1223dca84b9f3c75ac9d0ecd30b313f23f22f814",
    "1e704b7cbfcb73bd06dc1138e97288347e5bcdf0",
    "980d91faee505cadf36c721aed68269d00aceed4",
    "ea4fc8606d76091ae32f842fe2b35c29d1cdcdfe",
    "b45d0eb5f5ddda5841416bfa709f739419ce3533",
    "5541e8e15750979bda07a0739403354b325ca484",
    "5d8756e54d5be8f18a8e7d1d0320bc75d068b9f3",
    "1049f9d7cca9b9beffd8cdb1c8483af5fcfa534d",
    "7ff69676425f370583dcb991da6c198532486eb3",
    "8c2b8b8616e3f3ccc44c154a51d8cb3f0c88d3a1",
    "532097255d0f5f5eadaf4e0a081689a11e4c39ee",
    "461998f343c82b23afea2b2dc79347986208ea53",
    "e8ebfa0c3b49401c46b69c1cbd97ed2d13e0dbf1",
    "2d8d758dc1114fe81385dab8117138340e5d9d36",
    "011d5f6ff85630fe3426b5a990764321df8328bf",
    "974eea4f426f81a9de55dbd1f0f541b9c093e85a",
    "2df7fda10fffef9a17b1406e34fd044e5a212651",
    "13a9445d3e8a9ae3cac2eaa05b2a16c6f477b0c9",
    "37654bec4db3b689344bb5f38f0161eead304830",
    "dab636c06ae31498f626283c59a39fd35fe6f8d7",
    "6588958d81811f314ab9c3f4aca17b4d0e2cf5b7",
    "8c387158457db579a01a34f3a21d7fd1678412de",
    "66d1d67194ebce770294304c418c2866df4dfc01",
})
pdf_checks.update({
    "e1fb024afecd0fba91861a7371f8c335d23cffd2": (46, "sát hạch cấp giấy phép lái xe"),
    "fa92797652ebbb50aefc1f4065cac229be469a2f": (46, "xe cứu hộ giao thông đường bộ phục vụ công tác bảo đảm an ninh"),
    "77d94703dc8cd95809fde520ed3396e91e7232f2": (46, "Thay thế cụm từ"),
    "354a8762330465e6ce4df90c859eaf77fb4a8b41": (46, "Bộ trưởng Bộ Giao thông vận tải"),
    "6e727aa64cc3932a5c28ccc1d9fbd3e5f403cc11": (46, "Bãi bỏ cụm từ"),
    "ccf590581940840f0599ff442f2713913d72261a": (46, "Bãi bỏ khoản 3 Điều 6 và Điều 8"),
    "ee92ab277ef9c1123d294cb7e09ecc975c1a4ced": (46, "01 tháng 7 năm 2025"),
    "2d50cf7f575a148004792c16c841f731c03700b8": (46, "01 tháng 3 năm 2027"),
    "78b498e734a570a0f182059b18c8947e7d92ab95": (46, "Luật có quy định về thẩm quyền"),
    "548472072ed0d4f40b4b7e28807cce5e1cbc3b9f": (46, "thực hiện theo quy định tại Nghị định này"),
    "f8bcd8c94d2364a79f5e748086668ad8b5b75d51": (47, "có trách nhiệm tổ chức triển khai Nghị định này"),
    "cacf6f6dd1d20f3711597034be5ac6e3fb62cfb7": (17, "trong trường hợp bất khả kháng"),
    "feaf1316bb6cc5f5d5109edf3195866f958b639a": (17, "Sổ TAD (bản chính)"),
    "cffca459f24b0d050308d372a33c1aeec2fb8970": (18, "Trong thời hạn 01 ngày làm việc"),
    "32a623c8ccbadc63c93aae74d299be5a22500dd9": (18, "Trường hợp không gia hạn"),
    "6a77189f31dd71cc27fe6794d5e9e3379b67792e": (18, "Trả kết quả gia hạn thời gian lưu hành"),
})
seen_pdf_checks = set()
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] in {"supported", "unsupported"} and row["train_admitted"] is False and row["dataset_promotion"] is False
    assert row["verdict"] == ("unsupported" if row["unit_id"] in unsupported_ids else "supported")
    direct = row["direct_evidence"]
    direct_path = Path(direct["source_md"])
    direct_text = direct_path.read_text(encoding="utf-8")
    assert direct.get("quotes") and not direct.get("quote"), row["unit_id"]
    assert all(norm(q) and norm(q) in norm(direct_text) for q in direct["quotes"]), row["unit_id"]
    span = direct.get("source_span")
    if span:
        span_path = Path(span["source_md"])
        assert sha(span_path) == span["source_file_sha256"]
        source_text = span_path.read_text(encoding="utf-8")
        exact_span = source_text[span["span_start"]:span["span_end"]]
        assert hashlib.sha256(exact_span.encode("utf-8")).hexdigest() == span["exact_source_span_sha256"]
        assert norm(exact_span) in norm(direct_text)
    pdf_evidence = row.get("official_pdf_evidence")
    if row["unit_id"] in pdf_checks:
        page, phrase = pdf_checks[row["unit_id"]]
        assert pdf_evidence and pdf_evidence["page"] == page and len(pdf_evidence["quote"]) >= 15, row["unit_id"]
        if row["unit_id"] in full_pdf_quote_ids:
            assert pdf_evidence["quote"] == body["body"], row["unit_id"]
            assert "?" not in pdf_evidence["quote"], row["unit_id"]
        if phrase is not None:
            assert phrase in pdf_evidence["quote"], row["unit_id"]
        if row["unit_id"] == "96caa3fc55a7f453a74f300a737e56fe6efbdfda":
            assert pdf_evidence.get("pages") == [2, 3] and pdf_evidence["page"] == 2
        if row["unit_id"] == "f1bf99a1df457d9ab6965f2f5c74c6c6d1fbc6ec":
            assert pdf_evidence.get("pages") == [4, 5] and pdf_evidence["page"] == 4
        pdf_path = Path(pdf_evidence["source_pdf"])
        assert pdf_path.is_file() and sha(pdf_path) == pdf_evidence["pdf_sha256"]
        assert manifest["inputs"][str(pdf_path)] == pdf_evidence["pdf_sha256"]
        seen_pdf_checks.add(row["unit_id"])
    else:
        assert pdf_evidence is None
    for dep in row["dependency_evidence"]:
        dep_path = Path(dep["source_md"])
        dep_source = norm(dep_path.read_text(encoding="utf-8"))
        assert norm(dep["quote"]) in dep_source
        if dep.get("context_quote"):
            assert norm(dep["context_quote"]) in dep_source

for row in review["bodies"]:
    if row["body_id"] == "ND-156-2024::dieu_22::coverage_batch_1|sourcebody:fd701086302f46ed558b5144":
        assert row["verdict"] == "gap"
        ev = row["official_pdf_evidence"]
        assert ev and ev["page"] == 10 and ev["pdf_sha256"] == sha(Path(ev["source_pdf"]))
    if row["body_id"] == "ND-156-2024::dieu_21::coverage_batch_1|sourcebody:b5b021edd473c87a605a134f":
        assert row["verdict"] == "gap"
    if row["body_id"] == "ND-156-2024::dieu_14::coverage_batch_1|sourcebody:59020eba5b5053c408b93920":
        assert row["verdict"] == "gap"
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"]
    assert row["train_admitted"] is False
    if row["body_id"] == "ND-151-2024::dieu_11::coverage_batch_1|sourcebody:7323357c87fe9548401461de":
        assert row["verdict"] == "excluded_dependency"
    if row["body_id"] in {
        "LAW-TTATGTDB-2024::dieu_83::coverage_batch_2|sourcebody:039cd98659a7535b396666c0",
        "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:ed9fad9c38e73cbb2ab1003d",
        "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:e1b0f477c2063f13270eeb4e",
    }:
        assert row["verdict"] == "gap"

assert next(row for row in review["units"] if row["unit_id"] == "f0260268d1c86f90d1cf21c18d8b4012178b8587")["dependency_evidence"][0]["chunk_id"] == "ND-176-2024::dieu_2::khoan_1::diem_a::0004"
assert next(row for row in review["units"] if row["unit_id"] == "0666cef4c19df3cd0ad67a7eb8074aa19ef3d3c8")["dependency_evidence"][0]["chunk_id"] == "ND-176-2024::dieu_2::khoan_1::diem_b::0005"
assert next(row for row in review["units"] if row["unit_id"] == "3afb21fa3f402336f29c2574ef09792ba524052d")["dependency_evidence"][0]["chunk_id"] == "LAW-TTATGTDB-2024-P2::dieu_38::khoan_2::diem_a::0142"
assert next(row for row in review["units"] if row["unit_id"] == "68122d24daf363779af2375f654fbd7294a60830")["dependency_evidence"][0]["chunk_id"] == "LAW-TTATGTDB-2024-P2::dieu_38::khoan_1::diem_c::0139"
assert next(row for row in review["units"] if row["unit_id"] == "b0edfb658f8f9bba216039fb5753dcd5faff923f")["dependency_evidence"][0]["chunk_id"] == "LAW-TTATGTDB-2024-P2::dieu_38::khoan_2::diem_b::0143"
assert next(row for row in review["units"] if row["unit_id"] == "e60207b25bd7b0338b2ec7aa72e95f12b33edc0f")["dependency_evidence"][0]["chunk_id"] == "LAW-TTATGTDB-2024-P2::dieu_38::khoan_1::diem_d::0140"

assert next(row for row in review["units"] if row["unit_id"] == "0e94e18acab3623a744c1eef5c52e31320d320dc")["dependency_evidence"] and [d["chunk_id"] for d in next(row for row in review["units"] if row["unit_id"] == "0e94e18acab3623a744c1eef5c52e31320d320dc")["dependency_evidence"]] == ["LAW-TTATGTDB-2024-P2::dieu_36::khoan_2::diem_c::0117", "LAW-TTATGTDB-2024-P2::dieu_36::khoan_2::diem_d::0118"]
assert next(row for row in review["bodies"] if row["body_id"] == "ND-156-2024::dieu_8::coverage_batch_1|sourcebody:55cc82bf2b89cc6e80102ec5")["verdict"] == "gap"
assert next(row for row in review["bodies"] if row["body_id"] == "ND-156-2024::dieu_9::coverage_batch_1|sourcebody:230ade5868a66ff90520966a")["verdict"] == "excluded_locator"


assert next(row for row in review["bodies"] if row["body_id"] == "ND-158-2024::dieu_29::coverage_batch_1|sourcebody:dae9ff900ac62d46aa76a1ad")["verdict"] == "excluded_locator"
nd176_dep = next(row for row in review["bodies"] if row["body_id"] == "ND-176-2024::dieu_7::coverage_batch_1|sourcebody:864551ccd77dcc169ee22484")
assert nd176_dep["verdict"] == "excluded_dependency" and nd176_dep["train_admitted"] is False
assert nd176_dep["official_pdf_evidence"]["page"] == 5 and "176-nd.signed.pdf" in nd176_dep["official_pdf_evidence"]["source_pdf"]
assert nd176_dep["official_pdf_evidence"]["pdf_sha256"] == "23705e4c5feac319726879b4a976fcd41b31bb5850ec38594e29735a0e86889b"
assert norm(nd176_dep["official_pdf_evidence"]["quote"]) == norm(expected_bodies["ND-176-2024::dieu_7::coverage_batch_1|sourcebody:864551ccd77dcc169ee22484"]["body"].split("\n\n# ", 1)[0])
assert len(nd176_dep["dependency_evidence"]) == 1 and nd176_dep["dependency_evidence"][0]["chunk_id"] is None
nd184_heading = next(row for row in review["bodies"] if row["body_id"] == "ND-184-2025::dieu_27::coverage_batch_1|sourcebody:f6b21cd703f82af008eb90fd")
assert nd184_heading["verdict"] == "excluded_locator" and nd184_heading["official_pdf_evidence"]["page"] == 45
assert nd184_heading["official_pdf_evidence"]["pdf_sha256"] == "39b1de0315d85dd4ba33cc91c03a5c3480d0fcb204f52c0b77037b9785cb8048"
art7_locator = next(row for row in review["bodies"] if row["body_id"] == "ND-176-2024::dieu_7::coverage_batch_1|sourcebody:973372215003982a7b6b5280")
assert art7_locator["verdict"] == "excluded_locator" and art7_locator["train_admitted"] is False
assert art7_locator["official_pdf_evidence"]["page"] == 5
assert art7_locator["official_pdf_evidence"]["pdf_sha256"] == "23705e4c5feac319726879b4a976fcd41b31bb5850ec38594e29735a0e86889b"
assert norm(art7_locator["official_pdf_evidence"]["quote"]) == norm(re.sub(r"^##\s+", "", expected_bodies["ND-176-2024::dieu_7::coverage_batch_1|sourcebody:973372215003982a7b6b5280"]["body"]))
assert next(digest for path, digest in manifest["inputs"].items() if Path(path).resolve() == (ROOT / "data/laws/raw/LAW-DUONGBO-2024_bundle/ND-158-2024.pdf").resolve()) == "2c9a9e4dbaebf415b33980370b3c184b50d1edc4b220b7f473674527a1c47fe5"
assert next(digest for path, digest in manifest["inputs"].items() if Path(path).resolve() == (ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf").resolve()) == "64c50afe88122a43fd632955bc3b1a3bc15a235c5cf34157847c58b89099a557"
assert next(digest for path, digest in manifest["inputs"].items() if Path(path).resolve() == (ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-176-2024/176-nd.signed.pdf").resolve()) == "23705e4c5feac319726879b4a976fcd41b31bb5850ec38594e29735a0e86889b"
assert next(digest for path, digest in manifest["inputs"].items() if Path(path).resolve() == (ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-184-2025/184-nd.signed.pdf").resolve()) == "39b1de0315d85dd4ba33cc91c03a5c3480d0fcb204f52c0b77037b9785cb8048"
assert next(digest for path, digest in manifest["inputs"].items() if Path(path).resolve() == (ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-218-2026/218-ndcp.signed.pdf").resolve()) == "5dc73f63af285c3f7ec9c707922d31d7070c50d83153121e26ab10fb85d4d8d3"


assert next(row for row in review["bodies"] if row["body_id"] == "ND-158-2024::dieu_44::coverage_batch_1|sourcebody:b61e05c7be144756419ea4aa")["verdict"] == "gap"
assert next(row for row in review["bodies"] if row["body_id"] == "ND-158-2024::dieu_44::coverage_batch_1|sourcebody:b61e05c7be144756419ea4aa")["official_pdf_evidence"]["page"] == 59

nd184_dep = next(row for row in review["bodies"] if row["body_id"] == "ND-184-2025::dieu_27::coverage_batch_1|sourcebody:a4d84e984aa0d5779e1aef97")
assert nd184_dep["verdict"] == "excluded_dependency" and nd184_dep["train_admitted"] is False
assert nd184_dep["official_pdf_evidence"]["page"] == 46
assert "điểm a, điểm đ khoản 1 Điều này" in nd184_dep["official_pdf_evidence"]["quote"]
assert [d["pdf_page"] for d in nd184_dep["dependency_evidence"]] == [12, 13]
assert all(Path(d["pdf_source"]).is_file() and sha(Path(d["pdf_source"])) == d["pdf_sha256"] for d in nd184_dep["dependency_evidence"])
assert [d["source_locator"].split("page ")[-1] for d in nd184_dep["dependency_evidence"]] == ["12", "13"]

cov = progress["coverage"]
expected = {"bounded_units": 613, "supported_units": 411, "unsupported": 6, "reviewed_units": 419, "unreviewed_units": 194, "complete_local_bodies": 372, "gap_bodies": 9, "excluded_bodies": 8, "excluded_dependency_bodies": 4, "unresolved_bodies": 1, "unreviewed_bodies": 161}
for key, value in expected.items():
    assert cov[key] == value, (key, cov[key], value)
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False
assert next(digest for path, digest in manifest["inputs"].items() if Path(path).resolve() == (ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-156-2024/156-nd.signed.pdf").resolve()) == "377af2a5f5b5adad92b782c0246fbb8beae0476afe0662c1e5083ef7ab5e49b6"
assert {row["unit_id"] for row in review["units"] if row["verdict"] == "unsupported"} == unsupported_ids
assert review["unit_verdicts"] == {"supported": 382, "unsupported": 5}
assert review["body_verdicts"] == {"complete_local": 347, "gap": 9, "excluded_locator": 6, "excluded_dependency": 4}
assert seen_pdf_checks == set(pdf_checks)
assert any("Markdown editions remain globally unapproved" in item for item in review["limitations"])
print(json.dumps({"gate": "PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS", "batches": 61, "units": len(review["units"]), "bodies": len(review["bodies"]), "supported_total": cov["supported_units"], "unsupported_total": cov["unsupported"], "unreviewed_total": cov["unreviewed_units"], "reviewed_percent": cov["reviewed_percent_of_bounded_units"], "train_admitted": False, "provider_calls": 0}, ensure_ascii=False))
