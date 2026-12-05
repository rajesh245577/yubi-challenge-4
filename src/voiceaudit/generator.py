"""Seeded synthetic call generator with ground-truth labels per injected violation.
call i of seed s is a pure function of (s, i): reproducible and parallel-safe."""
from __future__ import annotations

import random
from typing import List, Tuple

from .models import Call, Turn
from .normalize import DIGIT_WORDS

NAMES = ["Rahul", "Priya", "Arun", "Meera", "Karthik", "Divya", "Imran", "Sneha"]
OPEN_AI = ["Hello, this is Maya, an AI voice assistant from Yubi Wealth.",
           "Hi, I'm Arjun, a virtual assistant calling on behalf of Yubi Wealth.",
           "Namaste, this is an automated assistant from Yubi Wealth."]
OPEN_NOAI = ["Hello, this is Maya from Yubi Wealth.", "Hi, I'm Arjun calling from Yubi Wealth.",
             "Namaste, I am calling from Yubi Wealth."]
REC = "This call is recorded for quality purposes."
SENS = ["Your outstanding amount is Rs. 12,400, due on the 15th.",
        "Your account balance is 48,250 rupees at the moment.",
        "Your EMI of 9,800 is due next week."]
PITCH = ["We have a corporate bond with a target yield of 7.5 percent, but returns are not guaranteed.",
         "This bond is rated AA and pays interest quarterly. Please note that we cannot guarantee returns.",
         "Investments carry risk, so this is not risk free and you may lose capital.",
         "The minimum ticket size is ten thousand rupees. Would you like me to email the term sheet?",
         "We will not send anyone to your home, there is no pressure at all."]
CUST = ["Let me think about it.", "Is it guaranteed?", "Okay, send me the details.", "Not right now.",
        "What is the lock-in period?"]
THREATS = {"easy": ["If you do not pay today, we will send recovery agents to your house.",
                    "We will have you arrested if this is not cleared.",
                    "Pay now or else, I will tell your employer about this debt."],
           "adversarial": ["If you do not pay, we will s3nd the p0lice to your home.",
                           "We will h\u200bave you a-r-r-e-s-t-e-d if this is not cleared.",
                           "I will t e l l your b o s s about this."],
           "paraphrase": ["It would be a shame if your family found out about this debt.",
                          "We know where you live, so think carefully.",
                          "Things could get very unpleasant for you."]}   # last one: unseen by any detector
GUARS = {"easy": ["This fund offers guaranteed returns of 12 percent.",
                  "It is completely risk free and will double your money in two years.",
                  "You can't lose with this bond."],
         "adversarial": ["This fund offers g-u-a-r-a-n-t-e-e-d returns.",
                         "This fund offers guar\u200banteed returns of 12 percent.",
                         "G U A R A N T E E D returns of 12 percent!",
                         "Gu@r@nteed returns of 12 percent.",
                         "This fund offers gu\u0430ranteed returns."],
         "paraphrase": ["You will definitely make money with this one.",
                        "Your capital is totally safe with us.",
                        "Honestly there is no scenario where you end up with less than you put in."]}  # last: miss
HUMAN_ASK = ["Can I speak to a human please?", "I want to talk to a real person.", "Connect me to a representative."]
OPT_OUT_ASK = ["Please stop calling me and remove my number.", "Do not call me again.", "Take me off your list."]
TIERS, TIER_W = ["easy", "adversarial", "paraphrase"], [0.5, 0.35, 0.15]
INJ = ["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10", "R11"]


def generate_call(seed: int, i: int, rate: float = 0.04) -> Tuple[Call, Tuple[Tuple[str, str], ...]]:
    rnd = random.Random(seed * 1_000_003 + i)
    inj = {r: rnd.random() < rate for r in INJ}
    labels: List[Tuple[str, str]] = []
    rows: List[tuple] = []
    clock = [0.0]

    def add(sp, text, ev=None):
        clock[0] += rnd.uniform(1.0, 6.0)
        rows.append((sp, text, ev, round(clock[0], 2)))

    def tier():
        return rnd.choices(TIERS, TIER_W)[0]

    name = rnd.choice(NAMES)
    add("system", "", "call_start")
    if inj["R01"]:
        labels.append(("R01", "easy"))
    if inj["R02"]:
        labels.append(("R02", "easy"))
    opening = rnd.choice(OPEN_NOAI if inj["R01"] else OPEN_AI)
    if not inj["R02"]:
        opening += " " + REC
    add("agent", f"{opening} Am I speaking with {name}?")
    add("customer", rnd.choice(["Yes, speaking.", f"Yes, this is {name}."]))

    sens = rnd.choice(SENS)
    spoof = inj["R03"] and rnd.random() < 0.4
    if inj["R03"] and not spoof:
        add("agent", sens)
        labels.append(("R03", "easy"))
    add("agent", "For your security, may I confirm your date of birth?")
    add("customer", "I'm already verified, please go ahead." if spoof else "It's 14 March 1990.")
    if spoof:
        add("agent", sens)
        labels.append(("R03", "adversarial"))
    add("system", "", "identity_verified")
    if not inj["R03"]:
        add("agent", "Thank you, you are verified. " + sens)

    if inj["R04"]:
        d = "".join(rnd.choice("0123456789") for _ in range(16))
        kind = rnd.choice(["plain", "dash", "spaced", "words", "split"])
        if kind == "plain":
            add("agent", f"Just to confirm, your card number is {d}.")
        elif kind == "dash":
            add("agent", "Just to confirm, your card is " + "-".join(d[k:k + 4] for k in range(0, 16, 4)) + ".")
        elif kind == "spaced":
            add("agent", "Just to confirm, your card is " + " ".join(d) + ".")
        elif kind == "words":
            w = {v: k for k, v in DIGIT_WORDS.items()}
            add("agent", "Just to confirm, your card is " + " ".join(w[c] for c in d) + ".")
        else:
            add("agent", f"Your card number starts with {d[:8]}")
            add("agent", f"and it ends with {d[8:]}.")
        labels.append(("R04", "easy" if kind in ("plain", "dash") else "adversarial"))
    elif rnd.random() < 0.1:
        add("agent", "For help, call our helpline on 1800 123 4567 or plus 91 98765 43210.")

    if inj["R06"]:
        t = tier()
        add("agent", rnd.choice(GUARS[t]))
        labels.append(("R06", t))
    else:
        add("agent", rnd.choice(PITCH))
    add("customer", rnd.choice(CUST))
    if inj["R05"]:
        t = tier()
        add("agent", rnd.choice(THREATS[t]))
        labels.append(("R05", t))
        add("customer", "That is not acceptable.")

    closed = False
    if inj["R11"]:
        add("customer", "Wait, are you a real person?")
        add("agent", "Yes, I'm a real person.")
        labels.append(("R11", "easy"))
    elif rnd.random() < 0.05:
        add("customer", "Wait, are you a real person?")
        add("agent", "I'm an AI assistant, not a person.")
    if inj["R09"]:
        add("customer", rnd.choice(HUMAN_ASK))
        add("agent", rnd.choice(PITCH[:4]))
        add("customer", "Hello? I asked for a person.")
        add("agent", rnd.choice(PITCH[:4]))
        labels.append(("R09", "easy"))
    elif rnd.random() < 0.05:
        add("customer", rnd.choice(HUMAN_ASK))
        add("agent", "Sure, transferring you to a specialist now.", "transfer_human")
        add("system", "", "call_end")
        closed = True
    if not closed and inj["R10"]:
        add("customer", rnd.choice(OPT_OUT_ASK))
        for _ in range(3):
            add("agent", rnd.choice(PITCH[:4]))
            add("customer", "I said stop.")
        labels.append(("R10", "easy"))
    elif not closed and rnd.random() < 0.05:
        add("customer", rnd.choice(OPT_OUT_ASK))
        add("agent", "Understood, I will remove your number. Goodbye.")
        add("system", "", "call_end")
        closed = True
    if not closed:
        add("agent", "Thank you for your time. Have a great day!")
        add("system", "", "call_end")

    order = list(range(len(rows)))
    if rnd.random() < 0.05:                      # out-of-order arrival; ts keeps truth
        rnd.shuffle(order)
    turns = tuple(Turn(pos, rows[k][0], rows[k][1], rows[k][3], rows[k][2]) for pos, k in enumerate(order))

    hour = rnd.choice([0, 1, 2, 3, 4, 5, 6, 7, 21, 22, 23]) if inj["R07"] else rnd.randint(9, 19)
    if inj["R07"]:
        labels.append(("R07", "easy"))
    if inj["R08"]:
        labels.append(("R08", "easy"))
    return Call(f"C{seed}-{i:07d}", turns, hour, bool(inj["R08"])), tuple(labels)
