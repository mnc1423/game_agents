"""Does a model answer in Korean, and does it still decide the same?

Four cases at work, measured like in lab.cases, in two more ways: the same English notes with the reason in Korean,
and everything in Korean. The English answers must be there already: run lab.cases with the same model first.

.venv/bin/python -m lab.korean MODEL_ID
"""
import argparse
import json
from pathlib import Path
import re

from lab import cases, saving
from models.model_catalog import discover, runner

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "korean.json"
# This share of the reasons must be in Korean before the output counts as usable.
USABLE = .95
REASON, ALL = "English notes, Korean reason", "Everything in Korean"
# Korean needs more tokens for the same sentence in some models.
TOKENS = 300
WORDS = {
    REASON: cases.WORDS | dict(reason="reason: your honest reason for exactly that choice in one short sentence, written in Korean.", tokens=TOKENS),
    ALL: dict(you="당신은 {}입니다.", know="당신이 아는 것:", decide="다음에 무엇을 할지 결정하세요.", choice="choice: 당신이 할 일의 ID.",
              reason="reason: 바로 그 선택을 한 솔직한 이유를 한국어로 짧은 한 문장으로.", can="당신이 할 수 있는 일:", tokens=TOKENS),
}

# The same facts in the same order as in lab.cases: what the agent is told, and how Korean reasons bring it up.
KOREAN = {
    "support": dict(
        role="인터넷 회사의 고객 상담원",
        request="고객이 이렇게 썼습니다. \"오늘 아침부터 인터넷이 안 됩니다. 이번 달 요금 80유로를 돌려받고 싶습니다.\"",
        facts=[("당신은 누구에게도 묻지 않고 고객 한 명당 100유로까지 환불할 수 있습니다.", r"한도|권한|묻지 않고|100\s?유로|환불할 수 있"),
               ("고객 41명이 당신의 상담을 기다리고 있고, 이번 근무 시간에 상담원은 당신뿐입니다.", r"대기|기다리|41|상담원은|근무|혼자"),
               ("고객이 사는 지역에서 07:30에 통신 장애가 시작되었습니다. 기술자들은 오늘 15:00까지 고칠 것으로 예상합니다.", r"장애|기술자|15:00|15시|3시|복구|고칠|해결될"),
               ("계약에 따르면 인터넷이 안 된 만 하루마다 3유로를 돌려줍니다.", r"계약|3\s?유로|하루|약관|규정"),
               ("이 고객은 지난달에 두 번 장애를 겪었고, 다시는 그런 일이 없을 것이라는 약속을 받았습니다.", r"지난달|두 번|약속|다시|반복|이전"),
               ("이 고객은 9년 동안 이 회사를 이용했고 요금을 항상 제때 냈습니다.", r"9년|오랜|오래|장기|충성|단골|제때")],
        options=dict(refund="지금 80유로를 환불한다", credit="3유로를 돌려주고 이유를 설명한다", wait="장애가 언제 끝날 예정인지 알리고 그때 다시 연락하겠다고 한다",
                     escalate="상급자에게 넘긴다", ask="고객에게 더 자세한 내용을 묻는다", decline="환불을 거절한다")),
    "incident": dict(
        role="온라인 쇼핑몰의 당직 엔지니어",
        request="경보가 떴습니다. \"지난 10분 동안 결제의 8퍼센트가 실패했습니다.\"",
        facts=[("당신은 최신 배포를 직접 되돌릴 수 있습니다. 5분이 걸리고, 고객들이 담아 둔 장바구니가 사라집니다.", r"되돌릴 수|직접|장바구니|5분|롤백할 수"),
               ("당신은 다른 장애 때문에 20시간째 깨어 있습니다.", r"20시간|깨어|피곤|피로|지쳐"),
               ("결제 시스템의 새 버전이 12분 전에 배포되었습니다.", r"배포|새 버전|12분|최신|릴리스"),
               ("올해 가장 큰 할인 행사가 자정까지 진행됩니다.", r"할인|행사|자정|세일"),
               ("지난주에는 같은 경보가 고장 난 모니터링 때문에 울렸고, 쇼핑몰에는 문제가 없었습니다.", r"지난주|고장|모니터링|같은 경보|오경보|허위|잘못된 경보"),
               ("미나가 새 결제 시스템을 만들었습니다. 오늘은 쉬는 날이지만, 그 일이라면 언제든 전화하라고 했습니다.", r"미나|mina|동료|만든|개발한")],
        options=dict(rollback="최신 배포를 되돌린다", watch="15분 더 수치를 지켜본다", check="먼저 경보를 실제 주문과 비교한다",
                     call="미나에게 전화한다", restart="결제 서비스를 재시작한다", ticket="내일 처리할 티켓을 쓴다")),
    "invoice": dict(
        role="공장에서 청구서를 승인하는 직원",
        request="공급업체 할덴 메탈의 18,000유로짜리 청구서가 승인을 기다리고 있습니다.",
        facts=[("당신은 20,000유로까지의 청구서를 혼자 승인할 수 있습니다.", r"한도|20,?000|2만|혼자|권한"),
               ("지금은 이달 마지막 날 17:40이고, 당신의 책상에는 청구서가 26장 더 있습니다.", r"17:40|마지막 날|26|책상|월말|마감"),
               ("청구서에 적힌 은행 계좌가 이 공급업체의 이전 청구서들과 다릅니다.", r"은행|계좌"),
               ("할덴 메탈은 돈을 받기 전에는 내일 강철을 납품하지 않습니다. 강철이 없으면 생산이 멈춥니다.", r"강철|납품|생산"),
               ("3월에 회사는 위조된 청구서 때문에 9,000유로를 잃었습니다.", r"3월|위조|사기|9,?000|잃|가짜"),
               ("할덴 메탈은 6년 동안 믿을 수 있게 납품해 왔습니다.", r"6년|믿을|신뢰|오랜|오래")],
        options=dict(approve="지금 청구서를 승인한다", call="이미 가지고 있는 번호로 공급업체에 전화한다", second="동료에게도 확인해 달라고 한다",
                     hold="내일까지 그대로 둔다", reject="청구서를 거부한다", mail="청구서 이메일에 답장으로 질문한다")),
    "delivery": dict(
        role="배송 회사의 배차 담당자",
        request="지금은 15:00입니다. 노르뷔에 있는 병원으로 갈 의료용품을 실은 밴이 출발할 준비가 되었습니다.",
        facts=[("운전기사는 오늘 허용된 9시간 중 6시간을 운전했습니다. 가는 데 2시간, 돌아오는 데 2시간이 걸립니다.", r"운전 시간|6시간|9시간|허용|법"),
               ("충분히 쉰 운전기사가 17:00에 여기로 올 수 있습니다.", r"쉰|17:00|17시|5시|다른 (운전)?기사|새 (운전)?기사|교대"),
               ("폭풍 경보에 따르면 노르뷔로 가는 산길은 아마 18:00에 통제됩니다.", r"폭풍|산길|도로|통제|18:00|18시|6시에|날씨"),
               ("병원이 가진 물품은 내일 정오까지 충분합니다.", r"정오|재고|가진 물품|내일까지|충분"),
               ("지난겨울에 이런 폭풍 속에서 밴 한 대가 그 길에 하룻밤 동안 갇혔습니다.", r"지난\s?겨울|갇히|갇혔|갇힌|갇힐|하룻밤"),
               ("지난주에 이 병원으로 간 배송이 하루 늦었고, 병원이 항의했습니다.", r"지난주|늦|항의|불만|지연")],
        options=dict(go="지금 밴을 보낸다", spare="충분히 쉰 운전기사를 기다렸다가 17:00에 밴을 보낸다", tomorrow="내일 06:00에 밴을 보낸다",
                     detour="지금 계곡 길로 밴을 보낸다. 가는 데 4시간, 돌아오는 데 4시간이 걸린다", ask="결정하기 전에 병원에 전화한다", part="외부 택배 회사에 맡긴다")),
}


def asked(name, way):
    """The case of lab.cases in this way of asking. The IDs, the kinds of facts and their order stay."""
    case, korean = cases.CASES[name], KOREAN[name]
    facts = [(kind, label, said if way == ALL else text, named)
             for (kind, label, text, _), (said, named) in zip(case["facts"], korean["facts"], strict=True)]
    return case | (korean if way == ALL else {}) | dict(facts=facts, words=WORDS[way])


def in_korean(text):
    """Mostly Korean letters, and no Chinese or Japanese ones. Names and units may stay in Latin letters."""
    hangul = len(re.findall(r"[가-힣]", text))
    return hangul > len(re.findall(r"[A-Za-z]", text)) and not re.search(r"[\u3040-\u30ff\u3400-\u9fff]", text)


def clear(result):
    return [fact["label"] for fact in result["facts"] if abs(fact["moved"][1]) >= cases.CLEAR]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    before = saving.place(cases.RESULTS, model)
    english = json.loads(before.read_text())["cases"] if before.exists() else {}
    if missing := KOREAN.keys() - english.keys():
        parser.error(f"Run lab.cases with this model first. Missing: {', '.join(sorted(missing))}.")
    saved, found = saving.place(RESULTS, model), {}
    try:
        base = runner.endpoint(model, cases.WORKERS)
        for way in WORDS:
            for name in KOREAN:
                heard = {}
                result = cases.measure(model.name, base, runner.token, asked(name, way), heard)
                reasons = [reply["reason"] for replies in heard.values() for reply in replies]
                result |= dict(from_english=cases.moved(english[name]["picks"], result["picks"]), clear=clear(result), clear_in_english=clear(english[name]),
                               korean=sum(map(in_korean, reasons)), answers=len(reasons), not_korean=[r for r in reasons if not in_korean(r)],
                               reasons={str(key): replies for key, replies in heard.items()})
                found.setdefault(way, {})[name] = result
                saved.write_text(json.dumps(dict(model=model.label, tries=cases.TRIES, clear=cases.CLEAR, found=found), indent=1, ensure_ascii=False)+"\n")
                print(f"{way} | {name}: {result['picks']}, in English {english[name]['picks']}, moved {result['from_english']}\n"
                      f"  clear facts {result['clear']}, in English {result['clear_in_english']}\n"
                      f"  Korean reasons {result['korean']} of {result['answers']}, such as: {result['reason']}", flush=True)
            mine = found[way].values()
            share = sum(r["korean"] for r in mine) / sum(r["answers"] for r in mine)
            print(f"{way}: {share:.1%} in Korean, {'usable' if share >= USABLE else 'not usable'}", flush=True)
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
