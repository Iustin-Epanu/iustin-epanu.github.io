"""The letter dial: IUSTIN EPANU spelled around a ring, one achievement per letter.

Every title starts with its letter, so the eleven entries read down the page as
the name. The facts behind each entry are in facts.json; "when" and "proof" are
looked up there by the caller where they exist.
"""

# id, letter, {lang: (title, figure, figure label, text)}, when, page, proof, proof label
LETTERS = [
    dict(id="cassini", letter="I",
         en=("In first place", "1st of 19", "teams at the 12th CASSINI Hackathon Romania",
             "Co-founder, CEO and pitch lead of Phage. The win came with 2,000 euros and Romania's place at the European final of this EU Space Programme hackathon."),
         ro=("Întâi la CASSINI", "1 din 19", "echipe la a 12-a ediție CASSINI Hackathon România",
             "Cofondator, CEO și pitcher la Phage. Premiul: 2.000 de euro și locul României în finala europeană a hackathonului Programului Spațial al UE."),
         when=("27 to 29 November 2026", "27-29 noiembrie 2026"), page="/projects/phage/",
         proof="https://business-review.eu/tech/it/team-phage-wins-first-prize-worth-e2000-with-a-technology-that-detects-errors-and-attacks-on-gnss-signals-304046",
         proof_label=("Business Review", "Business Review")),
    dict(id="waggle", letter="U",
         en=("Uniting AI agents", "184", "pull requests merged in about 30 hours",
             "He built waggle, which lets a team's coding agents (Claude Code, Codex, Gemini CLI, Cursor and more) work together across machines, end to end encrypted. Field-tested with up to 18 agent sessions on one repository."),
         ro=("Unește agenții AI", "184", "de pull requesturi integrate în circa 30 de ore",
             "A construit waggle, prin care agenții de programare ai unei echipe (Claude Code, Codex, Gemini CLI, Cursor și alții) lucrează împreună de pe mai multe calculatoare, criptat end-to-end. Testat cu până la 18 sesiuni pe același repository."),
         when=("November 2026 to present", "din noiembrie 2026"), page="/projects/waggle/",
         proof="https://wagglehub.dev", proof_label=("wagglehub.dev", "wagglehub.dev")),
    dict(id="resto", letter="S",
         en=("Seats, live", "35", "venues across 15 Romanian cities",
             "He co-founded Resto, which showed the restaurants with free tables right now, straight from their POS. Around 1,600 restaurants mapped. The project stopped in December 2026."),
         ro=("Scaune libere, live", "35", "de localuri în 15 orașe din România",
             "A cofondat Resto, aplicația care arăta restaurantele cu mese libere chiar acum, direct din POS. Aproximativ 1.600 de restaurante pe hartă. Proiectul s-a oprit în decembrie 2026."),
         when=("May to December 2026", "mai-decembrie 2026"), page="/projects/resto/",
         proof="https://restonow.app", proof_label=("restonow.app", "restonow.app")),
    dict(id="hackstage", letter="T",
         en=("Team captain", "Top 21", "finalist at HACKSTAGE 2026, Bucharest",
             "Led six people through a 24-hour AI build: Beach, Please! Rewind, which turns festival-goers' phone clips into personal films. He added a C++20 world model that simulates 133,000 festival-goers."),
         ro=("Top 21, căpitan", "24 h", "de construit la HACKSTAGE 2026, București",
             "A condus șase oameni la Beach, Please! Rewind, care transformă clipurile de pe telefon ale participanților în filme personale de festival. A adăugat un model în C++20 care simulează 133.000 de participanți."),
         when=("12 to 13 December 2026", "12-13 decembrie 2026"), page="/projects/bp-rewind/",
         proof="https://bp-rewind.vercel.app", proof_label=("Open the project", "Vezi proiectul")),
    dict(id="imperium", letter="I",
         en=("Imperium data scientist", "~20%", "lower running costs on frequent repeat routes, in his account",
             "Machine learning on road-freight history at Imperium Team SRL with TensorFlow, scikit-learn and OR-Tools, plus automated transport paperwork."),
         ro=("Imperium, data scientist", "~20%", "costuri mai mici pe rutele repetate frecvent, după spusele sale",
             "Machine learning pe istoricul de transport rutier la Imperium Team SRL, cu TensorFlow, scikit-learn și OR-Tools, plus automatizarea documentelor de transport."),
         when=("June 2024 to March 2025", "iunie 2024 - martie 2025"), page="/about/#work-imperium",
         proof="https://www.linkedin.com/in/iustinepanu", proof_label=("LinkedIn (self-reported)", "LinkedIn (autodeclarat)")),
    dict(id="nasa", letter="N",
         en=("NASA Space Apps", "16,376", "files from 24 NASA fire experiments, one agent",
             "Presenter of burnrate: an expert AI agent with 11 tools that traces every microgravity flame test to its source, with a guard that drops any experiment it cannot prove."),
         ro=("NASA Space Apps", "16.376", "de fișiere din 24 de experimente NASA, un singur agent",
             "Prezentatorul burnrate: un agent AI expert cu 11 unelte care leagă fiecare test cu flăcări în microgravitație de sursa lui și elimină orice experiment pe care nu îl poate dovedi."),
         when=("14 to 15 November 2026", "14-15 noiembrie 2026"), page="/projects/burnrate/",
         proof="https://burnrate.website", proof_label=("burnrate.website", "burnrate.website")),
    dict(id="edge", letter="E",
         en=("Edge LLM stack", "30B", "model, fully offline on a 24 GB laptop",
             "Custom Metal GPU kernels, speculative decoding and his own LoRA. 20 of 20 on a HumanEval+ subset, and 13 of 15 on AIME 2025 I after a bug fix and a re-run of the missed problems."),
         ro=("Edge LLM Stack", "30B", "model, complet offline pe un laptop cu 24 GB",
             "Nuclee GPU Metal proprii, decodare speculativă și un LoRA propriu. 20 din 20 pe un subset HumanEval+ și 13 din 15 la AIME 2025 I, după repararea unui bug și reluarea problemelor ratate."),
         when=("December 2026", "decembrie 2026"), page="/projects/edge-llm-stack/",
         proof="https://github.com/Iustin-Epanu/edge-frontier-llm-stack", proof_label=("Code on GitHub", "Codul pe GitHub")),
    dict(id="phage", letter="P",
         en=("Phage, guarding GPS", "19 of 20", "jamming and spoofing attacks flagged on Jammertest 2025 data",
             "An independent early warning for satellite positioning. The first alarm came at 6 seconds instead of 385, from a physics model of roughly 1 KB."),
         ro=("Phage, de pază la GPS", "19 din 20", "de atacuri de bruiaj și falsificare detectate pe datele Jammertest 2025",
             "Un sistem independent de avertizare timpurie pentru poziționarea prin satelit. Prima alarmă la 6 secunde în loc de 385, dintr-un model fizic de circa 1 KB."),
         when=("November 2026 to present", "din noiembrie 2026"), page="/projects/phage/",
         proof="https://www.romania-insider.com/life/satellite-navigation-monitoring-tool-wins-cassini-hackathon-romania",
         proof_label=("Romania Insider", "Romania Insider")),
    dict(id="alphazero", letter="A",
         en=("AlphaZero-style bot", "11th", "worldwide, 5th in Romania, Cloudflight Data/AI",
             "He drove a Claude Opus autopilot and a self-play bot (MCTS, PyTorch, ONNX) through more than 10 model generations in one day."),
         ro=("AlphaZero ca model", "Locul 11", "în lume, 5 în România, Cloudflight Data/AI",
             "A condus un autopilot Claude Opus și un bot antrenat prin self-play (MCTS, PyTorch, ONNX) prin peste 10 generații de model într-o singură zi."),
         when=("23 October 2026", "23 octombrie 2026"), page="/projects/ccc-data-ai/",
         proof="https://github.com/Iustin-Epanu/ccc-ai-engineer-data-ai", proof_label=("Code on GitHub", "Codul pe GitHub")),
    dict(id="ninth", letter="N",
         en=("Ninth in the world", "3rd", "in Romania, 42nd Cloudflight Coding Contest, Classic",
             "Team Krateo pre-built a Claude Code workflow in which one coordinator agent ran three helpers in parallel."),
         ro=("Numărul 9 în lume", "Locul 3", "în România, a 42-a ediție Cloudflight Coding Contest, Classic",
             "Echipa Krateo a pregătit un flux Claude Code în care un agent coordonator conducea trei agenți ajutători în paralel."),
         when=("23 October 2026", "23 octombrie 2026"), page="/projects/ccc-classic/",
         proof="https://github.com/Iustin-Epanu/ccc-ai-engineer-classic", proof_label=("Code on GitHub", "Codul pe GitHub")),
    dict(id="university", letter="U",
         en=("University, year two", "9.83", "out of 10, year 1 average",
             "BSc in Artificial Intelligence at Babeș-Bolyai University, on a state-funded place, in one of the first cohorts of the new programme."),
         ro=("Universitate, anul 2", "9,83", "din 10, media anului 1",
             "Licență în Inteligență Artificială la Universitatea Babeș-Bolyai, la buget, într-una dintre primele generații ale noului program."),
         when=("September 2025 to present", "din septembrie 2025"), page="/about/#education",
         proof="https://www.cs.ubbcluj.ro/", proof_label=("Faculty website", "Site-ul facultății")),
]

SLOTS = 13            # 6 letters, a dot, 5 letters, a dot
STEP = 360 / SLOTS


def slot(i):
    return i if i < 6 else i + 1


def ring(lang, hidden=False):
    """The eleven letters (as links) and two dots, placed around a circle by CSS."""
    k = 0 if lang == "en" else 1
    out = []
    for i, x in enumerate(LETTERS):
        label = f"{x['letter']}: {x[lang][0]}"
        attr = ' tabindex="-1"' if hidden else f' aria-label="{label}"'
        out.append(f'<a style="--s:{slot(i)}" href="#{x["id"]}"{attr}><b>{x["letter"]}</b></a>')
        if i in (5, 10):
            out.append(f'<i style="--s:{slot(i) + 1}"></i>')
    return "".join(out)
