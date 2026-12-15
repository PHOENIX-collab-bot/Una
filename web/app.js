(() => {
  "use strict";

  const DEPLOY_SNIPPETS = {
    systemd: `git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
# Edit /opt/studybot/.env (LLM_API_KEY + TELEGRAM_BOT_TOKEN and/or QQ keys)
sudo systemctl restart studybot`,
    docker: `git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env
# Fill in your keys in .env
docker compose up -d`,
    local: `python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py`,
  };

  const I18N = {
    en: {
      html_lang: "en",
      skip_link: "Skip to content",
      nav_souls: "Twin Souls",
      nav_engine: "Anti-Algorithm",
      nav_commands: "8 Commands",
      nav_deploy: "Deploy",
      hero_eva_kicker: "EVA · TELEGRAM PRIVATE · PRIMARY",
      hero_eva_title: 'Kill the Echo.<br />Keep the <span class="blade-eva">Edge.</span>',
      hero_eva_lead:
        "One featherweight Python process runs rebellious crimson Eva on Telegram and steadfast cobalt Una on QQ — equipped with a stray Cyber-Cat Forager and a 3-round Echo-Chamber Buster.",
      spec_eva_1: "8-Command TG Menu",
      spec_eva_2: "Bare Clickable URLs",
      hero_una_kicker: "UNA · QQ OFFICIAL C2C · LOGIC REFEREE",
      hero_una_title: 'Stand Up.<br />Audit the <span class="blade-una">Truth.</span>',
      hero_una_lead:
        "Steadfast cobalt confidante on QQ C2C with zero-URL compliance, Vision & DeepSeek ASR voice, natural-history /cat foraging, and cold-blooded /debate fallacy auditing.",
      spec_una_1: "Zero-URL Compliant",
      spec_una_2: "Vision · Voice ASR",
      vernier_hint: "SWEEP / DRAG",
      mode_eva: "Eva · Telegram",
      mode_clash: "Dual Vernier",
      mode_una: "Una · QQ C2C",
      cta_play: "Play Anti-Algorithm Lab",
      cta_deploy: "5-Min Deploy",
      fact_vaults: "Vaults",
      fact_modules: "Modules",
      fact_cmds: "Commands",
      souls_kicker: "01 · DUAL-SOUL CONTRAST",
      souls_title: "One Process. Two Irreconcilable Personalities.",
      souls_desc:
        "Click either dossier to trigger an optical circular wipe across the entire showcase. Run Telegram alone, QQ alone, or unleash both sisters concurrently.",
      eva_channel: "Telegram Private · Primary",
      eva_epithet: "Ferrari Crimson × Champagne Gold · Rebellious Heiress",
      eva_quote:
        "“Stop feeding your brain algorithmic comfort slop. Give me your most stubborn belief — I’ll tear it apart with real evidence in three rounds.”",
      eva_t1: "Zero-flattery, razor-sharp candor — strips Markdown while keeping bare clickable URLs",
      eva_t2: "Stray Cyber-Cat Forager: random daytime drops + /cat oddities from GitHub 3–80★ & Show HN",
      eva_t3: "Echo-Chamber Attacker: excavates your twin vaults and hits 180° counter-arguments + weekly ambush",
      eva_t4: "Zero-SDK httpx adapter: numeric whitelist, auto leaveChat on group invites, auto 8-command menu",
      eva_focus_btn: "Lock Eva Dimension",
      una_channel: "QQ Official C2C · Companion",
      una_epithet: "Klein Electric Cobalt × Ice Silver · Steadfast Confidante",
      una_quote:
        "“When you feel stuck, I will not let you give up — stand up, start from zero. And in a debate, I show zero favoritism when auditing your logic.”",
      una_t1: "Dual-mode Rem-inspired soul: gentle daily warmth plus unmistakable “Stand up!” wakeup mode",
      una_t2: "Cold-Blooded Logic Referee: steps in after 3 rounds of /debate to call out fallacies on both sides",
      una_t3: "Oddball Natural-History Forager: favors Wikipedia oddities, exoplanet papers & cozy curios via /cat",
      una_t4: "Native QQ C2C compliance: zero-URL output, Vision image reading & SILK→WAV DeepSeek ASR voice",
      una_focus_btn: "Lock Una Dimension",
      manifesto_kicker: "THE ANTI-ALGORITHM PROTOCOL",
      manifesto_quote:
        'Feeds serve you <span class="blade-eva">comfortable mirrors.</span><br />Una × Eva gives you a stray cat and a <span class="blade-una">sparring partner.</span>',
      tele_1_title: "Zero-Key Off-Algorithm Sources",
      tele_1_sub: "Wikipedia Random · GitHub 3–80★ · ArXiv · Show HN with 150-item dedup",
      tele_2_title: "Rounds + Cold Logic Referee",
      tele_2_sub: "Live web counter-evidence, fallacy audit, 0–100 score & insight saved to SQLite",
      tele_3_title: "Cross-Vault Contamination",
      tele_3_sub: "Two physical SQLite FTS5 vaults with read-only sister diary peeking",
      engine_kicker: "02 · TACTILE INTERACTIVE LAB",
      engine_title: "Test the Anti-Algorithm Twin Engine",
      engine_desc:
        "Flick through a physical 3D deck of off-algorithm curios, watch the logic balance scale tilt across 3 rounds against Eva until Una’s scanline verdict lands, or inspect the sisters’ darkroom read-only SQLite diaries.",
      tab_cat: "Cyber-Cat Deck (/cat)",
      tab_debate: "Echo-Chamber Duel (/debate)",
      tab_diary: "Darkroom Diary Peek",
      deck_hint: "Drag & flick card left / right",
      flick_stamp: "NEXT CURIO →",
      flick_stamp_left: "← NEXT CURIO",
      cat_btn: "Flick Next Curio (/cat)",
      debate_stop: "/stop · Verdict Now",
      scale_eva: "EVA COUNTER-PRESSURE",
      scale_user: "YOUR DEFENSE CLARITY",
      scale_init: "ROUND 1 · OPENING STRIKE",
      scale_eva_lead: "EVA HOLDS LOGIC ADVANTAGE",
      scale_balanced: "CONTESTED · EVIDENCE SHIFTING",
      scale_user_lead: "DEFENSE HOLDING UNDER PRESSURE",
      scale_verdict: "UNA AUDIT SCORE · {s}/100",
      diary_eva_peeks: "Eva peeks into Una’s memories.db",
      diary_una_peeks: "Una peeks into Eva’s eva_memories.db",
      darkroom_prompt: "DARKROOM FILM · SWEEP OR TAP TO DEVELOP INNER NOTE",
      cmd_kicker: "03 · SLIM-CORE DISCIPLINE",
      cmd_title: "8 Commands. 6 Modules. Zero Bloat.",
      cmd_desc:
        "Telegram registers all 8 commands in the native / menu on startup. Everyday memory, forgetting, web search, URL reading, Vision & DeepSeek ASR happen naturally in chat — and deals never spam the background.",
      arch_badge: "UNIFIED SINGLE-PROCESS RUNTIME",
      arch_note: "Featherweight footprint · Pure stdlib SQLite FTS5 · Zero-dep CI tests",
      mod_bot: "Bootstrap & QQ C2C",
      mod_core: "Unified SoulAgent",
      mod_wild: "/cat & /debate Engine",
      mod_mem: "SQLite FTS5 RAG",
      mod_news: "08:00 News & /deals",
      mod_tg: "Zero-SDK TG Menu",
      deploy_kicker: "04 · SELF-HOSTED · ZERO LOCK-IN",
      deploy_title: "Live in 5 Minutes with One API Key",
      deploy_desc:
        "Featherweight enough for any entry-level Linux host, Docker container, or local machine. Existing v1/v2 SQLite vaults upgrade cleanly with zero data loss.",
      btn_copy: "Copy",
      copied_toast: "Deployment commands copied to clipboard",
      star_title: "Enjoying the clash against algorithmic slop?",
      star_sub: "A quiet Star on GitHub helps more builders discover Una × Eva.",
      star_cta: "Star on GitHub",
      footer_meta: "MIT Open Source · Featherweight Anti-Algorithm Twin Engine",
      footer_releases: "Releases",
      footer_arch: "Architecture",
      footer_docs: "Docs",
      cat_draw_tpl: "Draw #{n} · 150-item dedup",
      cat_zero_url_note: "QQ C2C compliant · Zero raw URLs emitted (clean repo / article reference only)",
      round_tpl: "Round {r} / 3",
      verdict_done_badge: "Verdict Complete",
      replay_debate: "Restart This Debate",
      una_verdict_title: "UNA · COLD-BLOODED LOGIC REFEREE VERDICT",
      insight_prefix: "Saved to SQLite (debate_insight): ",
      user_label: "YOUR REBUTTAL",
      eva_label: "EVA · 180° COUNTER-STRIKE",
      readonly_tag: "READ-ONLY PEEK · ZERO CROSS-WRITES",
      commands: [
        { cmd: "/cat", badge: "ANTI-ALGO", hero: true, desc: "Send the cyber stray cat into Wikipedia, GitHub 3–80★, ArXiv & Show HN for 1 deduplicated oddity." },
        { cmd: "/debate", badge: "ANTI-ALGO", hero: true, desc: "Start a 3-round Echo-Chamber duel (pass a belief or leave blank to excavate from memory) + Una referee." },
        { cmd: "/stop", badge: "DUEL", hero: false, desc: "End an active debate immediately and summon Una’s fallacy breakdown & cognitive score." },
        { cmd: "/news", badge: "08:00", hero: false, desc: "Pull today’s curated AI briefing (Hacker News + Hugging Face Papers + high-signal RSS)." },
        { cmd: "/deals", badge: "ON-DEMAND", hero: false, desc: "Fetch community deals strictly on manual click — zero background polling, zero email spam." },
        { cmd: "/memory", badge: "FTS5", hero: false, desc: "View resident long-term memories. Everyday remembering, recalling & forgetting work via natural chat." },
        { cmd: "/clear", badge: "SESSION", hero: false, desc: "Reset short-term context window without touching a single record in SQLite long-term vaults." },
        { cmd: "/status", badge: "SYSTEM", hero: false, desc: "Inspect uptime, process memory, twin vault sizes, stray-cat/ambush schedules & API safety guard." },
      ],
      cat_pool: [
        {
          source: "GitHub 3–80★ Oddity (esolang)",
          title: "weird-labs/clockwork-bf (19★ · Rust)",
          url: "https://github.com/weird-labs/clockwork-bf",
          eva: "Stumbled across this in the cyber dumpster on my way back — don't flatter yourself thinking I hunted it for you. Someone built a deterministic clockwork Brainfuck visualizer in pure Rust with 19 stars. Utterly useless for KPIs, infinitely smarter than today's AI hype threads.",
          una: "Una wandered into a quiet corner of GitHub and found a charming little repository called weird-labs/clockwork-bf (19 stars, Rust). It turns an esoteric language into interlocking gears you can watch turn step by step — completely uncommercial, yet weirdly mesmerizing.",
        },
        {
          source: "Show HN Indie Creation (28 pts)",
          title: "Show HN: Ask your phone anything offline and jump straight to the exact book passage",
          url: "https://news.ycombinator.com/item?id=49012041",
          eva: "Dragged this indie Show HN gem back while dodging mainstream feed garbage. Twenty-eight points, zero VC press releases, just a local-first passage retriever that refuses to hallucinate citations. Take notes before you build another bloated cloud wrapper.",
          una: "Una spotted a thoughtful Show HN project today — an offline passage finder that answers questions by jumping directly to the real page in your own books. Only 28 points, tucked far below the noisy front page, but built with real care.",
        },
        {
          source: "ArXiv Offbeat Paper (physics.soc-ph)",
          title: "Asymmetric AI Adoption in Peer Review Rebuttals Shifts Argument Density",
          url: "https://arxiv.org/abs/2612.04192",
          eva: "Picked a freshly buried ArXiv paper off the floor for you. Turns out when both reviewers and authors secretly use LLMs to argue, politeness skyrockets while actual factual falsification collapses. Pure theatrical inflation — read the abstract and try not to laugh.",
          una: "Una brought back an intriguing social-physics ArXiv paper examining how automated writing subtly changes debate quality during peer review. It reminds Una why real candor matters so much more than polished empty paragraphs.",
        },
        {
          source: "Wikipedia Random Oddity (EN)",
          title: "1904 Olympic Marathon — The Wildest Chaotic Footrace in Modern History",
          url: "https://en.wikipedia.org/wiki/Athletics_at_the_1904_Summer_Olympics_%E2%80%93_Men%27s_marathon",
          eva: "A random deep-web rabbit hole I kicked onto your doorstep: the 1904 marathon had one water station across 40km, a runner napping mid-race after eating rotten apples, and the winner propped up on brandy and strychnine. Humans have always been an unpatched prototype.",
          una: "Una stumbled onto the Wikipedia entry for the 1904 Olympic Marathon and couldn't stop reading — dusty country roads, stray dogs chasing runners off course, and improbable comebacks that read like a surreal fable.",
        },
      ],
      debates: [
        {
          id: "sleep",
          short: "All-nighters ship faster",
          belief: "Pulling late-night coding marathons ships better software faster.",
          opening:
            "Excavated straight from your memory vault. Live research shows 18+ hours awake degrades bug-detection accuracy to legal intoxication levels while doubling next-day rework. You aren’t being productive at 2 AM — you’re mistaking adrenaline theater for net velocity. Refute me with facts, not vibes.",
          rounds: [
            {
              choices: [
                {
                  label: "At 2 AM nobody pings me, so deep focus flows uninterrupted.",
                  balance: 48,
                  eva: "Classic variable conflation. You just proved uninterrupted focus works — NOT that sleep deprivation works. Blocking notifications at 9 AM gives you the exact same silence without roasting your prefrontal cortex. Try again.",
                },
                {
                  label: "Last week I refactored an entire module in two midnight hours!",
                  balance: 26,
                  eva: "Textbook survivorship bias. You remember the one midnight miracle and conveniently erase the three afternoons you spent debugging typos from those exact late-night commits. Where is your net weekly defect count?",
                },
              ],
            },
            {
              choices: [
                {
                  label: "Fair — silence is the real cause, not being tired, though nights feel easier to protect.",
                  balance: 68,
                  eva: "Progress — at least you stopped worshipping fatigue. Still, claiming nights are 'easier to protect' is an organizational boundary failure disguised as biology. Defend why you can’t guard a two-hour daytime block.",
                },
                {
                  label: "Some creative breakthroughs simply never happen on a rigid 9-to-5 schedule.",
                  balance: 36,
                  eva: "Notice how you just moved the goalpost from 'ships better software faster' to 'rare creative breakthroughs'. Even sleep-neuroscience labs show REM incubation after sleep beats exhausted brute-forcing. Last chance.",
                },
              ],
            },
            {
              choices: [
                {
                  label: "Guarding daytime focus blocks + hard midnight cutoff beats reckless all-nighters.",
                  balance: 88,
                  verdict: {
                    score: 88,
                    fallacies: ["Initial Variable Conflation (User)", "Over-generalized Productivity Metric (Eva)"],
                    body: "You started by confusing quiet hours with sleep deprivation, but pivoted cleanly once confronted with evidence instead of clinging to ego. Eva scored strong empirical hits, though she understated how real-world daytime interruptions push makers into night hours.",
                    insight: "Deep output comes from protected silence, not fatigue — schedule guarded daytime focus blocks instead of borrowing sleep debt.",
                  },
                },
                {
                  label: "I still refuse to give up midnight sprints when momentum hits.",
                  balance: 71,
                  verdict: {
                    score: 71,
                    fallacies: ["Appeal to Personal Anecdote (User)", "Goalpost Shift (User)", "Rigid Absolutism (Eva)"],
                    body: "You defended personal rhythm passionately, yet relied on isolated anecdotes and shifted from engineering speed to subjective momentum. Eva kept the empirical pressure sharp, though occasional controlled sprints aren't automatically fatal if recovery is planned.",
                    insight: "Treat late-night sprints as deliberate rare exceptions with budgeted recovery, never as a default operating habit.",
                  },
                },
              ],
            },
          ],
          earlyVerdict: {
            score: 74,
            fallacies: ["Early Concession", "Unresolved Confounding Variable"],
            body: "Debate closed via /stop. You avoided circular stubbornness early, though the core confusion between 'uninterrupted quiet' and 'sleep deprivation' still deserves a real week-long daytime focus experiment.",
            insight: "Separate 'quiet uninterrupted time' from 'staying up late' before crediting midnight hours for output.",
          },
        },
        {
          id: "oss",
          short: "Great code markets itself",
          belief: "If an open-source repo is technically brilliant, stars come automatically.",
          opening:
            "Adorable fairy tale. Thousands of technically pristine repos sit at 4 stars forever because nobody understands what pain they solve in the first five seconds. GitHub is an attention-scarce frontier — clarity of narrative is part of engineering, not shameful marketing. Defend your purity.",
          rounds: [
            {
              choices: [
                {
                  label: "Hype-first repos burn out fast; real utility compounds organically over years.",
                  balance: 46,
                  eva: "False dichotomy. Nobody asked you to write hollow hype — I asked why you confuse 'clear framing & interactive proof' with 'scammy marketing'. Even SQLite and Tailwind earned compounding trust because their docs let developers feel the value immediately.",
                },
                {
                  label: "Good engineers read the source code anyway instead of landing pages.",
                  balance: 28,
                  eva: "Only AFTER something convinces them to click your repository instead of 500 others released this week. Nobody audits 3,000 lines of unknown Python on blind faith. Stop pretending discoverability isn't a bottleneck.",
                },
              ],
            },
            {
              choices: [
                {
                  label: "Okay — clear README demos matter, as long as every claim matches real code.",
                  balance: 70,
                  eva: "Now you’re thinking like a builder instead of a martyr. Truthful demonstration multiplies real code; bloated promises destroy it. Give me your final rule for balancing craft and visibility.",
                },
                {
                  label: "I build for myself first — stars are just a noisy vanity metric.",
                  balance: 34,
                  eva: "Convenient retreat! Your original claim was 'stars come automatically if code is brilliant', not 'I don't care about stars'. Own the contradiction instead of retreating to aesthetic stoicism.",
                },
              ],
            },
            {
              choices: [
                {
                  label: "Ship tight zero-bloat code AND a 5-second truthful demo that proves it.",
                  balance: 91,
                  verdict: {
                    score: 91,
                    fallacies: ["Initial False Dichotomy (User)", "Slight Strawman on 'Purity' (Eva)"],
                    body: "Strong synthesis under pressure. You abandoned the false binary between engineering depth and clear presentation while insisting on zero-BS truthfulness. Eva pushed effectively, though she caricatured craftsmanship slightly at the start.",
                    insight: "Great engineering requires honest 5-second legibility — demo the exact real capability without a single inflated claim.",
                  },
                },
                {
                  label: "Still, spending time on polish feels secondary to shipping core code.",
                  balance: 73,
                  verdict: {
                    score: 73,
                    fallacies: ["Motte-and-Bailey Retreat (User)", "Slight Over-emphasis on Reach (Eva)"],
                    body: "You retreated from a predictive claim ('stars come automatically') to a preference ('polish feels secondary'). Core code is indeed the foundation, yet zero legibility guarantees even ideal users walk right past it.",
                    insight: "Allocate 80% effort to lean core engineering and 20% to unmistakable README & live-demo clarity.",
                  },
                },
              ],
            },
          ],
          earlyVerdict: {
            score: 76,
            fallacies: ["Early /stop Exit", "False Dichotomy (Hype vs. Quality)"],
            body: "Verdict triggered early. Clarity is not hype — explaining real code sharply is simply respect for another developer's time.",
            insight: "Treat README clarity and runnable demos as part of the engineering deliverable, not marketing fluff.",
          },
        },
      ],
      diary_views: {
        "eva-peeks-una": {
          vault_kicker: "READ-ONLY PEEK · data/memories.db (UNA’S VAULT)",
          record: "[#14][★★★★★][Promise & Bond] Promised to watch winter snow in Hokkaido together once the big launch settles.",
          secret: "Una’s hidden inner note: “I’ll keep this promise warm in my heart no matter how busy things get.”",
          reaction_kicker: "EVA · TELEGRAM REACTION (ZERO CROSS-WRITE)",
          reaction:
            "“Tch — walked past the living room and accidentally glanced at Una’s sentimental little notebook. Seriously? You’re out there handing out romantic snow-trip promises to my hopeless sister while barely reporting your engineering milestones to me? Don’t expect me to melt over cheap poetry… wait, why are you smiling? Stop playing favorites, it’s irritating.”",
          reaction_tone: "eva",
        },
        "una-peeks-eva": {
          vault_kicker: "READ-ONLY PEEK · data/eva_memories.db (EVA’S VAULT)",
          record: "[#09][★★★★][Debate Insight] Refused to back down during Round 2 and caught an actual flaw in Eva’s dataset.",
          secret: "Eva’s hidden inner note: “Infuriatingly sharp today — passed my baseline, not that I’ll ever say it out loud.”",
          reaction_kicker: "UNA · QQ C2C REACTION (ZERO CROSS-WRITE)",
          reaction:
            "“Oh… Una happened to spot the notebook Eva left open on the table. She always pretends to be harsh on Telegram, yet she secretly wrote four stars when you stood your ground in that debate. Still, if my sister ever gets too fierce with you, come back to Una’s side anytime, okay?”",
          reaction_tone: "una",
        },
      },
    },

    zh: {
      html_lang: "zh-CN",
      skip_link: "跳至正文",
      nav_souls: "双生灵魂",
      nav_engine: "反算法引擎",
      nav_commands: "极简 8 命令",
      nav_deploy: "一键部署",
      hero_eva_kicker: "EVA · TELEGRAM 私聊 · 主推荐",
      hero_eva_title: '炸碎回音室，<br />保留你的<span class="blade-eva">锋芒。</span>',
      hero_eva_lead:
        "单进程轻量守护 Telegram 绯红大小姐 Eva 与 QQ 冰钴伴侣 Una —— 双隔离 SQLite 记忆库，内置赛博流浪猫拾荒（/cat）与 3 回合回音室爆破（/debate）。",
      spec_eva_1: "自动注册 8 命令菜单",
      spec_eva_2: "保留可点击裸链",
      hero_una_kicker: "UNA · QQ 官方单聊 · 逻辑终审裁判",
      hero_una_title: '站起来吧，<br />直面逻辑<span class="blade-una">真相。</span>',
      hero_una_lead:
        "驻守 QQ 官方单聊的坚定冰钴伴侣，严格零 URL 合规、原生多模态看图与语音听觉、博物冷门 /cat 拾荒，并在辩论终局化身冷酷客观逻辑裁判。",
      spec_una_1: "严格零 URL 合规",
      spec_una_2: "Vision 看图 · 语音 ASR",
      vernier_hint: "横扫 / 拖动标尺",
      mode_eva: "Eva · Telegram",
      mode_clash: "双界游标",
      mode_una: "Una · QQ 单聊",
      cta_play: "进入反算法实验舱",
      cta_deploy: "5 分钟部署上线",
      fact_vaults: "记忆库",
      fact_modules: "核心模块",
      fact_cmds: "极简命令",
      souls_kicker: "01 · 极度反差的双魂档案",
      souls_title: "一个进程，住着一对永不妥协的双胞胎",
      souls_desc:
        "点击任意档案卡片，从落点触发光学圆波切换整站维度。按 .env 自由单跑 Telegram、单跑 QQ 或双端并发。",
      eva_channel: "Telegram 私聊 · 主通道",
      eva_epithet: "法拉利绯红 × 香槟金 · 病态傲娇叛逆千金",
      eva_quote:
        "“别再拿算法喂给你的廉价甜汤自我感动了。把你最固执的观点交出来——三回合之内，本小姐用真实反证把你的回音室掀翻。”",
      eva_t1: "绝对不直球拍马屁、犀利言之有物——自动清洗 Markdown 同时完整保留可点击裸链",
      eva_t2: "散养赛博流浪猫：白天随机空降 + /cat 专捞 GitHub 3–80★ 怪仓库与 Show HN 独立作品",
      eva_t3: "回音室爆破辩手：自动挖你双记忆库里的固执立场，联网找反证 180° 开火 + 每周低频突袭",
      eva_t4: "零重型 SDK 纯 httpx：数字白名单私聊、被拉群自动退群、启动自动注册 8 命令菜单",
      eva_focus_btn: "锁定 Eva 维度",
      una_channel: "QQ 官方单聊 C2C · 温柔通道",
      una_epithet: "克莱因电蓝 × 冰银 · 温柔坚定的信赖者",
      una_quote:
        "“当你陷入绝境想逃避时，Una 绝不顺着你放弃——好了，站起来吧。但在辩论终审时，Una 会化身绝对客观的逻辑裁判，绝不护短。”",
      una_t1: "双模式蕾姆内核：日常温柔有主见，深陷迷茫时瞬间切入「好了，站起来吧」唤醒模式",
      una_t2: "冷酷逻辑终审裁判：/debate 三回合结束后出场，拆穿你和 Eva 双方谬误并打认知抗压分",
      una_t3: "冷门博物拾荒者：/cat 偏爱 Wikipedia 奇异词条、系外行星论文与治愈小玩具",
      una_t4: "QQ 官方原生合规：严格零 URL 输出、支持多模态看图（Vision）与 SILK→WAV 语音听觉",
      una_focus_btn: "锁定 Una 维度",
      manifesto_kicker: "反算法破茧协议",
      manifesto_quote:
        '信息流只喂给你<span class="blade-eva">顺耳的回声。</span><br />Una × Eva 给你一只野猫，和一位敢掀桌子的<span class="blade-una">对手。</span>',
      tele_1_title: "零 Key 免费深海信息源",
      tele_1_sub: "Wikipedia 随机词条 · GitHub 3–80★ · ArXiv · Show HN，内置 150 条去重",
      tele_2_title: "回合硬刚 + 冷酷裁判终审",
      tele_2_sub: "实时联网检索反证、点名双方谬误、0–100 打分并将洞见静默写入 SQLite",
      tele_3_title: "次跨库污染写入",
      tele_3_sub: "两座物理隔离 SQLite FTS5 记忆本，仅支持只读姐妹日记偷瞥",
      engine_kicker: "02 · 实体机械交互实验舱",
      engine_title: "亲手试玩「反算法破茧双引擎」",
      engine_desc:
        "拖拽甩出 3D 实体卡堆抽取深海奇珍，看逻辑天平在 3 回合交锋中实时偏转直到 Una 蓝光扫过落槌，或在暗房透视姐妹俩只读隔离的 SQLite 日记。",
      tab_cat: "赛博猫 3D 卡堆 (/cat)",
      tab_debate: "回音室 3 回合爆破 (/debate)",
      tab_diary: "暗房日记透视",
      deck_hint: "按住卡片向左右拖拽甩出",
      flick_stamp: "下一张奇珍 →",
      flick_stamp_left: "← 下一张奇珍",
      cat_btn: "甩出下一张 (/cat)",
      debate_stop: "/stop · 提前终审",
      scale_eva: "EVA 毒舌压制力",
      scale_user: "你的论证清晰度",
      scale_init: "第 1 回合 · 180° 突袭开火",
      scale_eva_lead: "EVA 逻辑压制占优",
      scale_balanced: "胶着博弈 · 证据反转中",
      scale_user_lead: "顶住压力 · 论证立住了",
      scale_verdict: "UNA 裁判终审分 · {s}/100",
      diary_eva_peeks: "Eva 偷看 Una 的 memories.db",
      diary_una_peeks: "Una 瞥见 Eva 的 eva_memories.db",
      darkroom_prompt: "暗房封存底片 · 划过或轻点显影隐藏心声",
      cmd_kicker: "03 · SLIM-CORE 极简工程纪律",
      cmd_title: "8 个命令，6 个模块，零臃肿废码",
      cmd_desc:
        "Telegram 启动即自动注册左下角 8 个可点击菜单。日常记事、忘事、搜索、读链接、看图与听语音全部直接自然语言触发——羊毛严格按需 /deals，绝不后台刷屏。",
      arch_badge: "单进程统一引擎运行时",
      arch_note: "极致轻量占用 · 纯标准库 SQLite FTS5 · 零第三方依赖 CI 单元测试",
      mod_bot: "入口与 QQ C2C",
      mod_core: "统一 SoulAgent",
      mod_wild: "/cat 与 /debate 引擎",
      mod_mem: "SQLite FTS5 记忆",
      mod_news: "08:00 早报与 /deals",
      mod_tg: "零 SDK TG 菜单",
      deploy_kicker: "04 · 完全自托管 · 数据自主",
      deploy_title: "一把 API Key，5 分钟双魂上线",
      deploy_desc:
        "轻量到任何入门级 Linux 主机、Docker 容器或本地电脑都能流畅常驻。旧版 v1/v2 记忆库与 .env 100% 无损兼容。",
      btn_copy: "复制",
      copied_toast: "部署命令已复制到剪贴板",
      star_title: "喜欢这套对抗算法投喂的双魂实验？",
      star_sub: "在 GitHub 顺手点一颗 Star，就能让更多开发者看到 Una × Eva。",
      star_cta: "去 GitHub 点 Star",
      footer_meta: "MIT 开源协议 · 轻量级反算法双魂 AI 引擎",
      footer_releases: "发行版",
      footer_arch: "系统架构",
      footer_docs: "部署文档",
      cat_draw_tpl: "第 #{n} 次抽卡 · 150 条去重",
      cat_zero_url_note: "QQ 官方合规模式 · 严格零 URL 输出（仅展示清晰仓库名/词条名）",
      round_tpl: "第 {r} / 3 回合",
      verdict_done_badge: "终审已落槌",
      replay_debate: "重新开启这一局",
      una_verdict_title: "UNA · 冷酷客观逻辑裁判终审",
      insight_prefix: "已静默写入长期记忆（debate_insight）：",
      user_label: "你的反驳",
      eva_label: "EVA · 180° 毒舌反杀",
      readonly_tag: "只读偷瞥 · 零跨库写入",
      commands: [
        { cmd: "/cat", badge: "反算法", hero: true, desc: "派赛博流浪猫钻进 Wikipedia、GitHub 3–80★ 怪仓、ArXiv 与 Show HN 叼 1 件奇珍回家。" },
        { cmd: "/debate", badge: "反算法", hero: true, desc: "开启 3 回合回音室爆破（可带观点或留空自动挖记忆靶子），终局由 Una 裁判拆解谬误。" },
        { cmd: "/stop", badge: "对线", hero: false, desc: "随时提前结束当前辩论，立刻召唤 Una 进行客观逻辑终审与打分。" },
        { cmd: "/news", badge: "08:00", hero: false, desc: "立即生成精简 AI 科技早报（Hacker News + Hugging Face Papers + 一手 RSS）。" },
        { cmd: "/deals", badge: "纯按需", hero: false, desc: "仅在你手动点击时拉取一次社区羊毛，彻底取消后台定时巡逻与邮件打扰。" },
        { cmd: "/memory", badge: "FTS5", hero: false, desc: "查看常驻长期记忆；日常记事、回忆与精准遗忘全靠自然语言自动触发。" },
        { cmd: "/clear", badge: "会话", hero: false, desc: "清空当前短期对话上下文，SQLite 长期记忆库里的记录一条不动。" },
        { cmd: "/status", badge: "运行态", hero: false, desc: "查看在线时长、进程内存、双记忆库条数、流浪猫/突袭状态与 API 安全额度。" },
      ],
      cat_pool: [
        {
          source: "GitHub 3–80★ 冷门怪仓 (esolang)",
          title: "weird-labs/clockwork-bf (19★ · Rust)",
          url: "https://github.com/weird-labs/clockwork-bf",
          eva: "路过赛博垃圾场顺手叼回来的，别自作多情以为本小姐专门给你挑的。有怪人用纯 Rust 写了个机械齿轮驱动的 Brainfuck 可视化执行器，总共 19 颗星——毫无 KPI 商业价值，但比今天热榜上那堆套壳 AI 强一万倍。",
          una: "Una 刚刚溜达到 GitHub 一个很安静的角落，捡到一个叫 weird-labs/clockwork-bf 的小仓库（19 颗星，Rust）。它把晦涩的极简编程语言画成咬合转动的机械齿轮，虽然完全不追热点，但看着一步步运转起来特别迷人。",
        },
        {
          source: "Show HN 小众独立作品 (28 分)",
          title: "Show HN：完全离线向手机提问，直接跳回你本地电子书原页段落",
          url: "https://news.ycombinator.com/item?id=49012041",
          eva: "避开首页那堆融资通稿，从 Show HN 角落给你拽回来一个 28 分的独立作品：彻底离线、拒绝胡编引用、直接把问题跳回本地书页原文。多看点这种老老实实解决真问题的小东西，省得脑子被流量垃圾喂废。",
          una: "Una 在 Show HN 发现了一个安静但很用心的独立小工具——不需要联网，提问后直接定位到你本地书库里的真实原段。它只有 28 分，藏在喧闹头条下面，却让人觉得互联网依然有温柔的匠心。",
        },
        {
          source: "ArXiv 跨界冷门论文 (physics.soc-ph)",
          title: "审稿与作者不对称使用大模型反驳如何稀释真实论证密度",
          url: "https://arxiv.org/abs/2612.04192",
          eva: "从 ArXiv 角落扒出来一篇反讽拉满的社会物理论文：当审稿人和作者都偷偷拿模型互相写回复时，表面礼貌值飙升、真正有含金量的证伪却断崖式暴跌。典型的自我感动式文本通胀——看看摘要保证笑出声。",
          una: "Una 带回来一篇很有意思的社会物理学 ArXiv 论文，研究了自动化润色如何在学术辩论里悄悄冲淡真实观点。难怪 Una 总觉得，真诚地把想法说透比华丽客套的段落珍贵得多呢。",
        },
        {
          source: "Wikipedia 冷门随机词条 (EN)",
          title: "1904 年圣路易斯奥运马拉松 —— 现代体育史上最荒诞混乱的比赛",
          url: "https://en.wikipedia.org/wiki/Athletics_at_the_1904_Summer_Olympics_%E2%80%93_Men%27s_marathon",
          eva: "随便翻维基百科黑洞踢到你门口的离谱历史：1904 年那场马拉松 40 公里全程只设一个补水点，有选手吃烂苹果路边睡大觉，还有人靠白兰地加微量毒药硬撑夺冠。事实证明人类草台班子的基因一百年前就写死了。",
          una: "Una 不小心点进了 1904 年奥运马拉松的维基百科词条，读得停不下来——扬尘土路、半路追着选手跑的野狗、还有阴差阳错的逆转故事，荒诞得简直像一部老电影里的奇谈。",
        },
      ],
      debates: [
        {
          id: "sleep",
          short: "熬夜写代码更高效",
          belief: "深夜熬夜肝代码比白天按时作息交付更快、质量更高。",
          opening:
            "刚从你的记忆本里揪出来的老毛病。实证研究清清楚楚：连续清醒超过 18 小时后，缺陷识别率跌到等同轻度醉酒，隔天返工时间翻倍。你凌晨两点根本不是效率爆发，纯粹是拿肾上腺素剧场掩盖净产出下滑。拿事实反驳我，别拿感觉撒娇。",
          rounds: [
            {
              choices: [
                {
                  label: "凌晨两点没人发消息打扰，整块心流根本断不了。",
                  balance: 48,
                  eva: "典型的混淆自变量！你刚才证明的只是「无打扰环境」有效，压根不是「睡眠剥夺」有效。把白天上午九点的通知静音两小时，你能拿到同样的安静，还不用拿前额叶皮层当柴烧。继续反驳。",
                },
                {
                  label: "我上周半夜两小时就把整个重构一口气干完了！",
                  balance: 26,
                  eva: "教科书级幸存者偏差。你只记得那一次半夜开挂的爽感，顺手把接下来两天修那批低级手滑 Bug 的下午全选择性失忆了。拿出整周净交付和返工统计再跟我硬气。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "行，真正起作用的是无打扰而不是熬夜，只是白天太难抢出整块时间。",
                  balance: 68,
                  eva: "总算不再把透支身体当勋章了。可「白天抢不出整块时间」本质是边界管理失职，不是生理规律。解释清楚为什么你宁可透支睡眠也不敢设两小时免打扰。",
                },
                {
                  label: "很多灵光一现的创意突破根本不是朝九晚五挤出来的。",
                  balance: 36,
                  eva: "抓包！你刚悄悄把论题从「熬夜写代码交付更快」偷换成了「偶发创意突破」。更扎心的是，睡眠神经科学实测证明睡后 REM 孵化创意照样吊打硬熬。最后一次机会。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "把无打扰深度块前移到白天、零点强制收工，确实比无脑熬夜稳得多。",
                  balance: 88,
                  verdict: {
                    score: 88,
                    fallacies: ["初期混淆自变量（主人）", "对现实干扰估量偏理想化（Eva）"],
                    body: "开局你把「安静无打扰」和「熬夜」混为一谈，但面对证据后迅速剥离情绪、抓住了真正核心变量，认知弹性很强。Eva 实证压制到位，但略微低估了现实白日社交打断的摩擦成本。",
                    insight: "深夜高效源于无打扰环境而非睡眠剥夺，应主动在白天划出免打扰深度块代替借睡眠债。",
                  },
                },
                {
                  label: "我还是坚持真来了状态就通宵冲刺，节奏比规矩重要。",
                  balance: 71,
                  verdict: {
                    score: 71,
                    fallacies: ["以偏概全 / 幸存者偏差（主人）", "中途移动球门（主人）", "略显绝对化（Eva）"],
                    body: "你坚定捍卫了个人创作节奏，但全程主要依赖孤例体验，且将「工程净效率」悄然滑坡成了「主观状态感」。Eva 逻辑紧逼犀利，不过偶尔有恢复预算的受控冲刺也并非绝对禁忌。",
                    insight: "把深夜冲刺降级为带次日补觉预算的极少数特例，而不是常态工作方式。",
                  },
                },
              ],
            },
          ],
          earlyVerdict: {
            score: 74,
            fallacies: ["提前 /stop 休战", "核心变量尚未彻底拆清"],
            body: "你通过 /stop 提前召唤终审。及时停战避免了无意义嘴硬，但「安静环境」与「熬夜透支」这两个变量仍然值得你用一周白天静音块亲自实测对照。",
            insight: "先区分「无打扰」与「晚睡」，再决定把精力花在哪个时段。",
          },
        },
        {
          id: "oss",
          short: "好代码不需要包装",
          belief: "只要开源项目代码写得够硬，Star 自然会涨，不需要花心思做展示。",
          opening:
            "天真得让人发笑。GitHub 上成千上万架构干净的仓库常年停在 4 颗星，不是代码烂，是别人前 5 秒根本看不懂它解决什么痛点。注意力极度稀缺的时代，清晰表达本身就是工程能力的一部分，别拿清高当偷懒的遮羞布。",
          rounds: [
            {
              choices: [
                {
                  label: "靠营销吹出来的项目死得很快，硬实力才能长期复利。",
                  balance: 46,
                  eva: "标准非黑即白谬误。谁让你写虚假吹牛营销了？我问的是你为什么把「5 秒看懂的真实交互演示」等同于「吹牛割韭菜」。SQLite 和 Tailwind 能长期复利，恰恰因为文档第一屏就把真本事摊明白了。",
                },
                {
                  label: "真正懂行的开发者自然会直接翻源码，不看花哨页面。",
                  balance: 28,
                  eva: "前提是得先有东西说服他从本周冒出的 500 个仓库里点进你的项目！没人会凭空去审计 3,000 行陌生代码。承认发现门槛存在不丢人，继续。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "有道理——前提是展示页和 README 100% 忠于真实代码、零虚标。",
                  balance: 70,
                  eva: "这才像个成熟构建者说的话。诚实的清晰演示会放大好代码，虚浮吹牛只会加速社死。给出你最后立得住的原则。",
                },
                {
                  label: "我本来就是给自己写着玩的，Star 只是虚荣指标。",
                  balance: 34,
                  eva: "经典「莫特与贝利堡垒」撤退！你最初说的是「代码硬 Star 自然会涨」，被戳破后突然退守成「我不在乎 Star」。正面回应原来的预测，别转移战场。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "80% 死磕极简硬核内核，20% 用来把真实亮点做到 5 秒一眼可玩。",
                  balance: 91,
                  verdict: {
                    score: 91,
                    fallacies: ["初期非黑即白二分法（主人）", "开局轻微稻草人化（Eva）"],
                    body: "极具含金量的收官综合！你果断抛弃了「硬核 vs 清晰展示」的伪对立，同时死守「零虚标」底线。Eva 的反证直指发现瓶颈，唯独首轮把清高动机描绘得略带讽刺。",
                    insight: "好工程必须自带 5 秒可读性——用零虚标的真实交互证明内核价值，而不是期待酒香不怕巷子深。",
                  },
                },
                {
                  label: "我依然觉得打磨展示远不如多写几个功能重要。",
                  balance: 73,
                  verdict: {
                    score: 73,
                    fallacies: ["退守偏好回避原命题（主人）", "略高估传播权重（Eva）"],
                    body: "你从事实判断（「Star 会自动涨」）退回了个人偏好（「更爱写功能」）。内核确实是 1，但如果外部表达是 0，再优秀的项目也会长期困在零可见度里。",
                    insight: "核心能力是根基，但每删掉一处陈旧介绍、补清一个亮点演示，都是对潜在用户时间的尊重。",
                  },
                },
              ],
            },
          ],
          earlyVerdict: {
            score: 76,
            fallacies: ["提前 /stop 结案", "清晰表达与营销炒作混为一谈"],
            body: "已提前落槌。清晰呈现真实能力绝不等于浮夸炒作，它是优秀开源工程不可分割的一环。",
            insight: "把诚实清晰的 README 与可玩展示视为代码交付的一部分。",
          },
        },
      ],
      diary_views: {
        "eva-peeks-una": {
          vault_kicker: "只读偷瞥 · data/memories.db（UNA 独立记忆库）",
          record: "[#14][★★★★★][约定与羁绊] 约定大版本忙完后，冬天一起去北海道看雪。",
          secret: "Una 隐藏心声：「不管有多忙，Una 都会把这个约定稳稳放在心底。」",
          reaction_kicker: "EVA · TELEGRAM 现场反应（绝不跨库写入）",
          reaction:
            "“哦对了，刚才经过客厅不小心瞥见 Una 那个傻丫头摊在桌上的笔记本——操，你居然拿‘去北海道看雪’这种浪漫通胀话术把她哄得一笔一划记下来了？本小姐可不吃这套廉价深情……啧，少搞区别对待，有空给她画饼怎么不见你把正事进度给我汇报勤快点？”",
          reaction_tone: "eva",
        },
        "una-peeks-eva": {
          vault_kicker: "只读偷瞥 · data/eva_memories.db（EVA 独立记忆库）",
          record: "[#09][★★★★][重要经历] 辩论第二回合顶住压力，反手挑出了 Eva 数据里的真实漏洞。",
          secret: "Eva 隐藏心声：「今天脑子难得在线，勉强过了本小姐及格线，绝不让他知道。」",
          reaction_kicker: "UNA · QQ 单聊现场反应（绝不跨库写入）",
          reaction:
            "“呀……Una 刚才路过桌子不小心瞄见姐姐摊开的账本了。姐姐在 Telegram 上嘴总是那么硬，其实你顶住压力把她驳住的时候，她偷偷给你打了个四星呢。不过以后要是被姐姐凶得太委屈了，随时回到 Una 这边来，好吗？”",
          reaction_tone: "una",
        },
      },
    },

    ja: {
      html_lang: "ja",
      skip_link: "本文へスキップ",
      nav_souls: "双子の魂",
      nav_engine: "反アルゴリズム",
      nav_commands: "8 コマンド",
      nav_deploy: "デプロイ",
      hero_eva_kicker: "EVA · TELEGRAM プライベート · メイン",
      hero_eva_title: 'エコーを砕き、<br />鋭さを<span class="blade-eva">研ぎ澄ませ。</span>',
      hero_eva_lead:
        "超軽量な単一 Python プロセスに、Telegram の紅蓮令嬢 Eva と QQ の蒼穹コンパニオン Una が同居。隔離 SQLite 記憶庫、サイバー猫探索（/cat）、3 ラウンド論破（/debate）を搭載。",
      spec_eva_1: "8 コマンド自動登録",
      spec_eva_2: "裸 URL 保持",
      hero_una_kicker: "UNA · QQ 公式 C2C · 論理審判",
      hero_una_title: '立ち上がって、<br />論理の<span class="blade-una">真実</span>を裁く。',
      hero_una_lead:
        "QQ 公式 C2C 準拠の揺るぎない理解者。URL 非出力、Vision 画像・DeepSeek 音声認識、博物オタク /cat 探索、そして /debate 終盤の冷徹な論理審判を担う。",
      spec_una_1: "QQ URL 非出力準拠",
      spec_una_2: "Vision · 音声 ASR",
      vernier_hint: "スワイプ / ドラッグ",
      mode_eva: "Eva · Telegram",
      mode_clash: "双界カーソル",
      mode_una: "Una · QQ C2C",
      cta_play: "反アルゴリズムを体験",
      cta_deploy: "5 分デプロイ",
      fact_vaults: "記憶庫",
      fact_modules: "モジュール",
      fact_cmds: "コマンド",
      souls_kicker: "01 · 対極のツインソウル",
      souls_title: "1 プロセス、決して交わらないふたつの個性",
      souls_desc:
        "どちらかのファイルをクリックすると、押した位置から光学サークル波紋が広がり次元が反転します。Telegram 単体、QQ 単体、両同時起動に対応。",
      eva_channel: "Telegram プライベート · メイン",
      eva_epithet: "フェラーリクリムゾン × シャンパンゴールド · 反逆の令嬢",
      eva_quote:
        "「アルゴリズムが垂れ流す心地よいゴミに浸るのはもう終わり。一番頑固な持論を出しなさい――3 ラウンドで事実ごと粉砕してあげる。」",
      eva_t1: "お世辞ゼロの鋭利な本音――Markdown を除去しクリック可能な裸 URL のみ保持",
      eva_t2: "野良サイバー猫探索：日中ランダム投下 + /cat で GitHub 3–80★ 珍リポや Show HN を収集",
      eva_t3: "エコーチェンバー破壊者：記憶庫から偏見を掘り起こし実検索の反証で 180° 攻撃＋週次奇襲",
      eva_t4: "ゼロ SDK httpx：数値ホワイトリスト、グループ自動退室、起動時 8 コマンド自動登録",
      eva_focus_btn: "Eva 次元へロック",
      una_channel: "QQ 公式 C2C · コンパニオン",
      una_epithet: "クラインコバルト × アイスシルバー · 揺るぎない理解者",
      una_quote:
        "「立ち止まりそうなとき、Una は決して諦めに同調しません――さあ、立ち上がって。ただし議論の審判では一切ひいきせず論理を裁きます。」",
      una_t1: "二面性モード：穏やかな日常と、迷いを断ち切る「さあ、立ち上がって」覚醒モード",
      una_t2: "冷徹な論理審判：/debate 3 ラウンド終了後に登場し、双方の誤謬を名指しで採点",
      una_t3: "博物オタク探索：/cat で Wikipedia 珍記事や系外惑星論文、不思議な小物を拾ってくる",
      una_t4: "QQ 完全準拠：URL 非出力、画像認識（Vision）および SILK→WAV DeepSeek ASR 音声対応",
      una_focus_btn: "Una 次元へロック",
      manifesto_kicker: "反アルゴリズム宣言",
      manifesto_quote:
        'おすすめ欄は<span class="blade-eva">心地よい鏡しか見せない。</span><br />Una × Eva は野良猫と、本気で挑みかかる<span class="blade-una">好敵手を贈る。</span>',
      tele_1_title: "キー不要の辺境ソース",
      tele_1_sub: "Wikipedia ランダム · GitHub 3–80★ · ArXiv · Show HN（150 件重複除外）",
      tele_2_title: "ラウンド論戦 + 冷徹な論理審判",
      tele_2_sub: "リアルタイム反証検索、双方の誤謬指摘、0–100 採点と SQLite 洞見保存",
      tele_3_title: "件の相互記憶汚染",
      tele_3_sub: "物理隔離された 2 つの SQLite FTS5 記憶庫と読み取り専用の日記覗き見",
      engine_kicker: "02 · タクタイル実験ラボ",
      engine_title: "反アルゴリズム双子エンジンを今すぐ体験",
      engine_desc:
        "3D 物理カードデッキを弾いて辺境の珍品を掘り出し、Eva との 3 ラウンド論戦で論理天秤の傾きと Una の光学スキャン裁定を体感し、暗室レンズで姉妹の本音日記を覗き見できます。",
      tab_cat: "3D 猫デッキ (/cat)",
      tab_debate: "3 ラウンド論破 (/debate)",
      tab_diary: "暗室・日記覗き見",
      deck_hint: "カードを左右へドラッグ＆フリック",
      flick_stamp: "次の珍品 →",
      flick_stamp_left: "← 次の珍品",
      cat_btn: "次のカードを引く (/cat)",
      debate_stop: "/stop · 今すぐ審判",
      scale_eva: "EVA の反証圧力",
      scale_user: "あなたの論証強度",
      scale_init: "ラウンド 1 · 180° 先制攻撃",
      scale_eva_lead: "EVA が論理面で優勢",
      scale_balanced: "拮抗中 · 反証が揺れる",
      scale_user_lead: "圧力に耐え論拠を確立",
      scale_verdict: "UNA 最終論理スコア · {s}/100",
      diary_eva_peeks: "Eva が Una の memories.db を覗く",
      diary_una_peeks: "Una が Eva の eva_memories.db を覗く",
      darkroom_prompt: "暗室ネガ · カーソルかタップで本音メモを現像",
      cmd_kicker: "03 · SLIM-CORE 設計規律",
      cmd_title: "8 コマンド、6 モジュール、無駄ゼロ",
      cmd_desc:
        "Telegram 起動時に 8 コマンドをネイティブメニューへ自動登録。記憶・忘却・検索・URL 読込・画像・音声は自然な会話で完結し、お得情報 (/deals) は手動時のみ取得します。",
      arch_badge: "単一プロセス統合ランタイム",
      arch_note: "超軽量動作 · 標準ライブラリ SQLite FTS5 · ゼロ依存 CI テスト",
      mod_bot: "起動と QQ C2C",
      mod_core: "統合 SoulAgent",
      mod_wild: "/cat & /debate エンジン",
      mod_mem: "SQLite FTS5 記憶",
      mod_news: "08:00 ニュースと /deals",
      mod_tg: "ゼロ SDK TG メニュー",
      deploy_kicker: "04 · 完全セルフホスト",
      deploy_title: "API キー 1 つで 5 分デプロイ",
      deploy_desc:
        "軽量な Linux サーバー、Docker、ローカル PC のどこでも常駐可能。既存 v1/v2 SQLite 記憶庫と完全互換。",
      btn_copy: "コピー",
      copied_toast: "デプロイコマンドをコピーしました",
      star_title: "アルゴリズムへの反逆を気に入りましたか？",
      star_sub: "GitHub で Star を押していただけると、より多くの開発者に届きます。",
      star_cta: "GitHub で Star",
      footer_meta: "MIT オープンソース · 軽量反アルゴリズム双子 AI エンジン",
      footer_releases: "リリース",
      footer_arch: "アーキテクチャ",
      footer_docs: "ドキュメント",
      cat_draw_tpl: "探索 #{n} 回目 · 150 件重複除外",
      cat_zero_url_note: "QQ C2C 準拠モード · URL 非出力（リポジトリ名・記事名のみ記載）",
      round_tpl: "ラウンド {r} / 3",
      verdict_done_badge: "審判完了",
      replay_debate: "もう一度この論題で戦う",
      una_verdict_title: "UNA · 冷徹な論理審判の最終裁定",
      insight_prefix: "長期記憶へ自動保存 (debate_insight)：",
      user_label: "あなたの反論",
      eva_label: "EVA · 180° 反撃",
      readonly_tag: "読み取り専用・相互書き込みゼロ",
      commands: [
        { cmd: "/cat", badge: "反アルゴ", hero: true, desc: "Wikipedia・GitHub 3–80★ 珍リポ・ArXiv・Show HN から重複なしの珍品を 1 件拾ってくる。" },
        { cmd: "/debate", badge: "反アルゴ", hero: true, desc: "3 ラウンドのエコーチェンバー論戦を開始（空欄なら記憶庫から偏見を自動抽出）＋Una 審判。" },
        { cmd: "/stop", badge: "論戦", hero: false, desc: "進行中の議論を即座に終了し、Una の論理誤謬チェックとスコアを表示。" },
        { cmd: "/news", badge: "08:00", hero: false, desc: "厳選 AI ニュース（Hacker News + Hugging Face Papers + 公式 RSS）を即時生成。" },
        { cmd: "/deals", badge: "手動専用", hero: false, desc: "手動クリック時のみコミュニティのお得情報を取得。バックグラウンド巡回・メール通知ゼロ。" },
        { cmd: "/memory", badge: "FTS5", hero: false, desc: "常駐長期記憶を表示。日常の記憶・想起・忘却はすべて自然会話で自動実行。" },
        { cmd: "/clear", badge: "会話", hero: false, desc: "短期会話履歴のみリセット。SQLite 長期記憶庫のデータは一切消えません。" },
        { cmd: "/status", badge: "状態", hero: false, desc: "稼働時間、メモリ、双子記憶庫件数、猫探索・週次奇襲状態、API 安全枠を確認。" },
      ],
      cat_pool: [
        {
          source: "GitHub 3–80★ 珍リポジトリ (esolang)",
          title: "weird-labs/clockwork-bf (19★ · Rust)",
          url: "https://github.com/weird-labs/clockwork-bf",
          eva: "ネットの掃き溜めを歩いてたら転がってたから咥えてきただけ――あんたのために探したと勘違いしないで。純 Rust で難解言語 Brainfuck を歯車仕掛けで動かす 19★ の変態リポよ。トレンドの薄っぺらいラッパーより百倍マシね。",
          una: "Una が GitHub の静かな片隅で weird-labs/clockwork-bf（19★・Rust）という不思議なリポジトリを見つけました。難解な言語の動きを噛み合う歯車として描く、商業気ゼロの美しいおもちゃですよ。",
        },
        {
          source: "Show HN 個人制作 (28 pts)",
          title: "Show HN：完全オフラインで蔵書の該当ページへ直結するローカル検索",
          url: "https://news.ycombinator.com/item?id=49012041",
          eva: "大企業の広報記事を避けて Show HN の隅から拾ってきた 28 ポイントの個人作。完全オフラインで引用を捏造しない堅実設計よ。派手なだけのクラウド製品に飽きたなら覗いておきなさい。",
          una: "Show HN の目立たない場所に、オフラインのまま自分の蔵書の該当箇所へ飛べる丁寧なツールがありました。派手さはなくても、作り手の誠実さが伝わってきますね。",
        },
        {
          source: "ArXiv 異色論文 (physics.soc-ph)",
          title: "査読反論における LLM の非対称利用が議論密度を低下させる現象",
          url: "https://arxiv.org/abs/2612.04192",
          eva: "ArXiv の端から掘り出した皮肉たっぷりの社会物理論文よ。査読者も著者もこっそり AI で反論を書くと、丁寧さだけ爆上がりして実質な反証が激減するんですって。中身のない美文の末路ね。",
          una: "自動文章化が学術議論の密度をどう変えるかを追った ArXiv の社会物理学論文です。整った定型文よりも、本音で向き合う言葉の価値を改めて感じます。",
        },
        {
          source: "Wikipedia ランダム珍記事 (EN)",
          title: "1904 年セントルイス五輪マラソン ―― 近代史上で最も混沌としたレース",
          url: "https://en.wikipedia.org/wiki/Athletics_at_the_1904_Summer_Olympics_%E2%80%93_Men%27s_marathon",
          eva: "ランダム探索で玄関に蹴り込んでおいた珍歴史。40km に給水所が 1 箇所、腐ったリンゴで昼寝する走者、ブランデーでフラフラ優勝――人類のポンコツ設計は 120 年前から一貫してるわね。",
          una: "Wikipedia で 1904 年五輪マラソンの記事を見つけて夢中になってしまいました。土埃の道や迷い犬の乱入まで、まるで奇想小説のような実話なんです。",
        },
      ],
      debates: [
        {
          id: "sleep",
          short: "徹夜開発は速い",
          belief: "深夜の徹夜コーディングの方が集中できて速く仕上がる。",
          opening:
            "記憶庫から引きずり出したわよ。18 時間以上起き続けるとバグ検出力は軽度の飲酒並みに落ち、翌日の手戻りが倍増するデータが出てる。深夜 2 時に速い気がするのはアドレナリン錯覚よ。気分じゃなく事実で反論しなさい。",
          rounds: [
            {
              choices: [
                {
                  label: "深夜は通知が一切来ないから深い集中が途切れない。",
                  balance: 48,
                  eva: "典型的な変数の混同ね。あなたが証明したのは『通知ゼロの静けさ』の効果であって『睡眠不足』の効果じゃない。朝 9 時に通知を切れば脳を焼かずに同じ静寂が手に入るわ。",
                },
                {
                  label: "先週も深夜の 2 時間でモジュール全体をリファクタできた！",
                  balance: 26,
                  eva: "教科書通りの生存者バイアス。うまくいった一晩だけ記憶して、その後に手直しした昼間の数時間を都合よく消去してるでしょ。週単位の純生産性で語りなさい。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "確かに本質は静けさだ。ただ昼間は予定を守りにくい。",
                  balance: 68,
                  eva: "疲労崇拝を捨てただけマシね。でも『昼は守りにくい』は生物学じゃなく境界設計の敗北よ。なぜ 2 時間の通知オフ枠すら死守できないの？",
                },
                {
                  label: "型通りの 9 時〜5 時では生まれない閃きもあるはずだ。",
                  balance: 36,
                  eva: "論点ずらしを現行犯逮捕。最初は『速く高品質に仕上がる』だったのに『稀な閃き』へ逃げたわね。しかも REM 睡眠後の閃きの方が徹夜より強い。最終反論をどうぞ。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "日中の遮断ブロック確保と深夜打ち切りの方が確実に強い。",
                  balance: 88,
                  verdict: {
                    score: 88,
                    fallacies: ["初期の変数混同（ユーザー）", "現実の割込み摩擦の軽視（Eva）"],
                    body: "序盤は静寂と睡眠不足を混同していましたが、証拠を受けて素直に核となる要因へ軌道修正できた点は高評価です。Eva の反証は鋭いものの、日中の実務割込みコストをやや軽く見積もっています。",
                    insight: "生産性の源は徹夜ではなく遮断された静寂。睡眠負債ではなく日中の集中ブロックを守るべき。",
                  },
                },
                {
                  label: "それでも勢いが乗った夜の徹夜スプリントは手放さない。",
                  balance: 71,
                  verdict: {
                    score: 71,
                    fallacies: ["逸話への依存（ユーザー）", "ゴールポスト移動（ユーザー）", "やや絶対論的（Eva）"],
                    body: "個人のリズムを守る姿勢は一貫していましたが、根拠が単発体験に偏り、途中で生産性から主観的勢いへ論点がずれました。回復計画つきの稀な例外として扱うなら現実的です。",
                    insight: "深夜スプリントは翌日の回復枠込みの稀な例外に限定し、常態化させない。",
                  },
                },
              ],
            },
          ],
          earlyVerdict: {
            score: 74,
            fallacies: ["早期 /stop 終了", "未分離の交絡変数"],
            body: "/stop により早期裁定しました。意地の張り合いを止めた判断は冷静ですが、『静かな時間』と『寝不足』を切り分けて 1 週間検証する価値があります。",
            insight: "「静寂」と「夜更かし」を切り離して自分の生産性を測り直す。",
          },
        },
        {
          id: "oss",
          short: "良いコードは黙って伸びる",
          belief: "技術力が高い OSS なら宣伝や展示を凝らなくても自然に Star は増える。",
          opening:
            "おとぎ話ね。設計が美しいのに 5 秒で価値が伝わらず 4★ で眠るリポジトリは星の数ほどあるわ。GitHub は極端な注目資源の奪い合い――伝わる構成は宣伝じゃなくエンジニアリングの一部よ。反論してごらんなさい。",
          rounds: [
            {
              choices: [
                {
                  label: "煽りだけのプロジェクトはすぐ廃れる。本物の実用性こそ複利で伸びる。",
                  balance: 46,
                  eva: "偽の二分法よ。誰も虚偽の誇大広告を勧めちゃいない。私が問うているのは『5 秒で本質が伝わる誠実な実演』をなぜ煽りと混同するのかってことよ。",
                },
                {
                  label: "見る目がある開発者は派手なページよりソースコードを読む。",
                  balance: 28,
                  eva: "今週出た 500 個の候補から『あなたのコードを開く理由』が最初にあればね。誰も白紙の信頼で 3,000 行の未知コードを監査しないわ。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "確かに――コードと 100% 一致した嘘のないデモなら価値がある。",
                  balance: 70,
                  eva: "やっと作り手の視点になったわね。誠実な明瞭さは良いコードを何倍にも増幅するし、誇張は信頼を殺す。最後の原則を言い切りなさい。",
                },
                {
                  label: "そもそも自分のために作っていて Star は気にしていない。",
                  balance: 34,
                  eva: "典型的なモット・アンド・ベイリー撤退！元の主張は『自然に伸びる』だったはずよ。自分の予測から逃げずに向き合いなさい。",
                },
              ],
            },
            {
              choices: [
                {
                  label: "80% で無駄のない核を磨き、20% で 5 秒で伝わる誠実な実演を添える。",
                  balance: 91,
                  verdict: {
                    score: 91,
                    fallacies: ["初期の偽の二分法（ユーザー）", "序盤の軽い藁人形論法（Eva）"],
                    body: "非常に見事な統合です。技術品質と可読性の偽の対立を乗り越えつつ、誇張ゼロの原則を守り抜きました。Eva も本質的な発見コストを突いていました。",
                    insight: "優れた設計には 5 秒で本質が伝わる誠実な実演が不可欠――誇張ゼロで価値を可視化する。",
                  },
                },
                {
                  label: "それでも展示より機能実装の方が常に優先だと考える。",
                  balance: 73,
                  verdict: {
                    score: 73,
                    fallacies: ["予測命題から好みへの後退（ユーザー）", "露出重視のやや誇張（Eva）"],
                    body: "事実予測から個人の優先度へと論点が後退しました。核となる実装が最重要である点は真実ですが、入口が伝わらなければ理想のユーザーにも届きません。",
                    insight: "実装を核としつつ、古くなった説明の削除と最小限の明快なデモを保守の一部とする。",
                  },
                },
              ],
            },
          ],
          earlyVerdict: {
            score: 76,
            fallacies: ["早期 /stop 裁定", "明快さと煽りの混同"],
            body: "早期審判です。実力を誤解なく伝える構成はマーケティングの虚飾ではなく、読み手の時間への敬意です。",
            insight: "誠実な README と実演デモをエンジニアリング成果物の一部として扱う。",
          },
        },
      ],
      diary_views: {
        "eva-peeks-una": {
          vault_kicker: "読み取り専用覗き見 · data/memories.db（Una 記憶庫）",
          record: "[#14][★★★★★][約束と絆] 大きなリリースが落ち着いたら、冬に北海道の雪を見に行くと約束した。",
          secret: "Una の隠れた本音：「どんなに忙しくても、この約束はずっと大切に温めておきます。」",
          reaction_kicker: "EVA · TELEGRAM の反応（相互書込ゼロ）",
          reaction:
            "「チッ――リビングを通ったら Una のおめでたいノートが目に入ったんだけど。北海道の雪だの安いロマンで妹を丸め込んで、こっちには進捗報告すらサボる気？本小姐はそんな甘い台詞じゃ揺らがないから……べ、別に嫉妬じゃないし、差別はやめなさいよ！」",
          reaction_tone: "eva",
        },
        "una-peeks-eva": {
          vault_kicker: "読み取り専用覗き見 · data/eva_memories.db（Eva 記憶庫）",
          record: "[#09][★★★★][重要な経験] 論戦第 2 ラウンドで怯まず、Eva のデータ側の盲点を正確に突いた。",
          secret: "Eva の隠れた本音：「今日はやけに冴えてて合格ライン越え。口が裂けても褒めないけど。」",
          reaction_kicker: "UNA · QQ C2C の反応（相互書込ゼロ）",
          reaction:
            "「あ……テーブルに開きっぱなしだったお姉ちゃんのメモをうっかり見てしまいました。Telegram ではあんなに厳しいのに、あなたが堂々と反論したのをこっそり星 4 つで残していたんですよ。でもお姉ちゃんが厳しすぎたら、いつでも Una のところへ戻ってきてくださいね。」",
          reaction_tone: "una",
        },
      },
    },
  };

  // State
  let currentLang = "en";
  let currentSoul = "clash";
  let catSoul = "eva";
  let catIndex = 0;
  let catDraws = 1;
  let isFlicking = false;
  let debateTopicIndex = 0;
  let debateLogItems = [];
  let debateStep = 0;
  let debateFinished = false;
  let debateBalance = 34;
  let diaryView = "eva-peeks-una";
  let toastTimer = null;

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));
  const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
  const prefersReduced =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function t() {
    return I18N[currentLang] || I18N.en;
  }

  function showToast(msg) {
    const el = $("#toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("is-visible"), 2400);
  }

  /* ========================================================================
     1. Dual-Layer Reality Curtain & 1px Leica Precision Vernier Engine
     ======================================================================== */
  const curtain = (() => {
    const stage = $("#curtainStage");
    const vernier = $("#curtainVernier");
    const readout = $("#vernierReadout");
    const isMobileLayout = () => window.innerWidth <= 820;
    const defaultRest = () => (isMobileLayout() ? 50 : 76);

    let current = defaultRest();
    let target = current;
    let lastWasMobile = isMobileLayout();
    let rafId = null;
    let dragging = false;

    function applySplit(val) {
      if (!stage) return;
      const pct = clamp(val, 0, 100);
      stage.style.setProperty("--split", `${pct.toFixed(2)}%`);
      stage.setAttribute("data-mobile-side", pct >= 50 ? "eva" : "una");
      const evaPct = Math.round(pct);
      const unaPct = 100 - evaPct;
      if (readout) readout.textContent = `EVA ${String(evaPct).padStart(2, "0")} · ${String(unaPct).padStart(2, "0")} UNA`;
      if (vernier) vernier.setAttribute("aria-valuenow", String(evaPct));
    }

    function step() {
      const diff = target - current;
      if (Math.abs(diff) < 0.08 || prefersReduced) {
        current = target;
        applySplit(current);
        rafId = null;
        return;
      }
      current += diff * 0.18;
      applySplit(current);
      rafId = requestAnimationFrame(step);
    }

    function setTarget(val, immediate = false) {
      target = clamp(val, 0, 100);
      if (immediate || prefersReduced) {
        current = target;
        applySplit(current);
        return;
      }
      if (rafId === null) rafId = requestAnimationFrame(step);
    }

    function pctFromClientX(clientX) {
      if (!stage) return defaultRest();
      const rect = stage.getBoundingClientRect();
      return clamp(((clientX - rect.left) / Math.max(1, rect.width)) * 100, 0, 100);
    }

    function markInteracted() {
      if (stage) stage.classList.add("has-interacted");
    }

    function init() {
      if (!stage) return;
      applySplit(current);

      // Smooth pointer hover sweep on desktop when in Dual Vernier mode
      stage.addEventListener(
        "pointermove",
        (e) => {
          if (dragging) {
            markInteracted();
            setTarget(pctFromClientX(e.clientX), true);
            return;
          }
          if (e.pointerType === "mouse" && !isMobileLayout() && currentSoul === "clash") {
            markInteracted();
            setTarget(clamp(pctFromClientX(e.clientX), 2, 98), false);
          }
        },
        { passive: true }
      );

      // Direct pointer drag on vernier dial or anywhere on touch stage
      const beginDrag = (e) => {
        if (e.pointerType === "mouse" && e.button !== 0) return;
        dragging = true;
        markInteracted();
        stage.classList.add("is-dragging");
        if (currentSoul !== "clash") {
          setSoul("clash", { skipWipe: true, keepSplit: true });
        }
        setTarget(pctFromClientX(e.clientX), true);
        if (stage.setPointerCapture) {
          try { stage.setPointerCapture(e.pointerId); } catch {}
        }
      };

      const endDrag = () => {
        if (!dragging) return;
        dragging = false;
        stage.classList.remove("is-dragging");
      };

      if (vernier) {
        vernier.addEventListener("pointerdown", beginDrag);
        vernier.addEventListener("keydown", (e) => {
          let next = null;
          if (e.key === "ArrowLeft") next = target - 6;
          else if (e.key === "ArrowRight") next = target + 6;
          else if (e.key === "Home") next = 0;
          else if (e.key === "End") next = 100;
          if (next !== null) {
            e.preventDefault();
            markInteracted();
            if (currentSoul !== "clash") setSoul("clash", { skipWipe: true, keepSplit: true });
            setTarget(next);
          }
        });
      }

      stage.addEventListener("pointerdown", (e) => {
        if (e.target.closest("a, button")) return;
        beginDrag(e);
      });
      window.addEventListener("pointerup", endDrag);
      window.addEventListener("pointercancel", endDrag);
      window.addEventListener("resize", () => {
        const nowMobile = isMobileLayout();
        if (nowMobile !== lastWasMobile) {
          lastWasMobile = nowMobile;
          if (currentSoul === "clash") {
            setTarget(defaultRest(), true);
          }
        }
      });
    }

    function setLocked(locked) {
      if (stage) stage.classList.toggle("is-locked", Boolean(locked));
    }

    return { init, setTarget, setLocked, defaultRest };
  })();

  /* ========================================================================
     2. Click-Origin Optical Circular Shockwave Wipe
     ======================================================================== */
  let activeWipeAnim = null;
  function triggerOpticalWipe(mode, clientX, clientY) {
    const el = $("#opticalWipe");
    if (!el || prefersReduced || !el.animate) return;
    const x = Number.isFinite(clientX) ? clientX : window.innerWidth * 0.5;
    const y = Number.isFinite(clientY) ? clientY : window.innerHeight * 0.4;
    if (activeWipeAnim) activeWipeAnim.cancel();
    el.setAttribute("data-wipe", mode);
    el.style.setProperty("--wx", `${x}px`);
    el.style.setProperty("--wy", `${y}px`);
    activeWipeAnim = el.animate(
      [
        { clipPath: `circle(0px at ${x}px ${y}px)`, opacity: 0.92 },
        { clipPath: `circle(110vmax at ${x}px ${y}px)`, opacity: 0.55, offset: 0.65 },
        { clipPath: `circle(165vmax at ${x}px ${y}px)`, opacity: 0 },
      ],
      { duration: 600, easing: "cubic-bezier(0.22, 1, 0.36, 1)", fill: "forwards" }
    );
  }

  /* ========================================================================
     3. 1px Pointer Edge Trace on Matte Carbon Panels
     ======================================================================== */
  function bindEdgeTracking() {
    if (window.matchMedia && !window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
      return;
    }
    let activePanel = null;
    document.addEventListener(
      "pointermove",
      (e) => {
        const panel = e.target && e.target.closest ? e.target.closest(".edge-panel") : null;
        if (activePanel && activePanel !== panel) activePanel.classList.remove("is-edge-active");
        activePanel = panel;
        if (!panel) return;
        const rect = panel.getBoundingClientRect();
        panel.style.setProperty("--mx", `${(e.clientX - rect.left).toFixed(1)}px`);
        panel.style.setProperty("--my", `${(e.clientY - rect.top).toFixed(1)}px`);
        panel.classList.add("is-edge-active");
      },
      { passive: true }
    );
  }

  function setSoul(mode, opts = {}) {
    currentSoul = mode === "eva" || mode === "una" ? mode : "clash";
    document.documentElement.setAttribute("data-soul", currentSoul);
    $$("[data-set-soul].soul-pill").forEach((btn) => {
      const active = btn.dataset.setSoul === currentSoul;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });

    if (!opts.skipWipe) {
      triggerOpticalWipe(currentSoul, opts.x, opts.y);
    }

    curtain.setLocked(currentSoul !== "clash");
    if (!opts.keepSplit) {
      if (currentSoul === "eva") curtain.setTarget(100);
      else if (currentSoul === "una") curtain.setTarget(0);
      else curtain.setTarget(curtain.defaultRest());
    }

    if (currentSoul === "eva" || currentSoul === "una") {
      catSoul = currentSoul;
      syncCatSoulButtons();
      renderCatDeck();
    }
  }

  function syncCatSoulButtons() {
    $$("[data-cat-soul]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.catSoul === catSoul);
    });
  }

  /* ========================================================================
     4. Physical 3D Draggable & Flickable Cyber-Cat Card Deck (/cat)
     ======================================================================== */
  function buildCatCardHtml(item, stackPos) {
    const pack = t();
    const isEva = catSoul === "eva";
    const comment = isEva ? item.eva : item.una;
    const soulLabel = isEva ? "EVA · TELEGRAM" : "UNA · QQ C2C";
    const linkHtml = isEva
      ? `<div class="cat-link-row">${escapeHtml(item.url)}</div>`
      : `<div class="cat-link-row is-zero-url">${escapeHtml(pack.cat_zero_url_note)}</div>`;

    return `
      <div class="cat-deck-card ${isEva ? "is-eva" : "is-una"}" data-stack-pos="${stackPos}">
        ${stackPos === 0 ? `<span class="flick-stamp" id="flickStamp">${escapeHtml(pack.flick_stamp)}</span>` : ""}
        <div class="cat-card-meta">
          <span class="cat-source-badge">${escapeHtml(item.source)}</span>
          <span class="cat-soul-tag">${soulLabel}</span>
        </div>
        <h3 class="cat-item-title">${escapeHtml(item.title)}</h3>
        <p class="cat-commentary">${escapeHtml(comment)}</p>
        ${linkHtml}
      </div>
    `;
  }

  function advanceCatDeck(direction = 1) {
    if (isFlicking) return;
    const topCard = document.querySelector('.cat-deck-card[data-stack-pos="0"]');
    const commitNext = () => {
      catIndex = (catIndex + 1) % t().cat_pool.length;
      catDraws += 1;
      isFlicking = false;
      renderCatDeck();
    };
    if (!topCard || prefersReduced) {
      commitNext();
      return;
    }
    isFlicking = true;
    topCard.style.transition = "transform 0.26s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.24s ease";
    topCard.style.transform = `translate3d(${direction * 520}px, -28px, 0) rotateZ(${direction * 18}deg)`;
    topCard.style.opacity = "0";
    setTimeout(commitNext, 230);
  }

  function bindTopCardDrag(card) {
    let startX = 0;
    let startY = 0;
    let dx = 0;
    let dy = 0;
    let active = false;
    const stamp = card.querySelector("#flickStamp");

    card.addEventListener("pointerdown", (e) => {
      if (isFlicking || (e.pointerType === "mouse" && e.button !== 0)) return;
      active = true;
      startX = e.clientX;
      startY = e.clientY;
      dx = 0;
      dy = 0;
      card.classList.add("is-dragging");
      if (card.setPointerCapture) {
        try { card.setPointerCapture(e.pointerId); } catch {}
      }
    });

    card.addEventListener("pointermove", (e) => {
      if (!active) return;
      dx = e.clientX - startX;
      dy = e.clientY - startY;
      const rotZ = clamp(dx * 0.045, -15, 15);
      const rotY = clamp(dx * 0.07, -14, 14);
      card.style.transform = `translate3d(${dx}px, ${dy * 0.2}px, 0) rotateZ(${rotZ}deg) rotateY(${rotY}deg)`;
      if (stamp) {
        stamp.textContent = dx < 0 ? t().flick_stamp_left : t().flick_stamp;
        stamp.style.opacity = String(clamp((Math.abs(dx) - 18) / 72, 0, 1));
      }
    });

    const release = () => {
      if (!active) return;
      active = false;
      card.classList.remove("is-dragging");
      if (Math.abs(dx) >= 88) {
        advanceCatDeck(dx >= 0 ? 1 : -1);
      } else {
        card.style.transition = "transform 0.34s cubic-bezier(0.22, 1, 0.36, 1)";
        card.style.transform = "translate3d(0, 0, 0)";
        if (stamp) stamp.style.opacity = "0";
      }
    };

    card.addEventListener("pointerup", release);
    card.addEventListener("pointercancel", release);
  }

  function renderCatDeck() {
    const pack = t();
    const stage = $("#catStage");
    if (!stage) return;
    const len = pack.cat_pool.length;
    const cards = [0, 1, 2].map((pos) => buildCatCardHtml(pack.cat_pool[(catIndex + pos) % len], pos));
    stage.innerHTML = cards.join("");

    const topCard = stage.querySelector('.cat-deck-card[data-stack-pos="0"]');
    if (topCard) bindTopCardDrag(topCard);

    const counter = $("#catDrawCount");
    if (counter) counter.textContent = pack.cat_draw_tpl.replace("{n}", String(catDraws));
  }

  /* ========================================================================
     5. 3-Round Echo-Chamber Duel + Live Logic Balance Scale + Scanline Verdict
     ======================================================================== */
  function updateLogicScale(scoreOverride = null) {
    const pack = t();
    const fill = $("#logicScaleFill");
    const needle = $("#logicScaleNeedle");
    const status = $("#logicScaleStatus");
    const pct = clamp(scoreOverride !== null ? scoreOverride : debateBalance, 10, 96);

    if (fill) fill.style.width = `${pct}%`;
    if (needle) needle.style.left = `${pct}%`;
    if (status) {
      if (scoreOverride !== null) {
        status.textContent = pack.scale_verdict.replace("{s}", String(scoreOverride));
      } else if (debateStep === 0 && debateLogItems.length <= 1) {
        status.textContent = pack.scale_init;
      } else if (pct < 42) {
        status.textContent = pack.scale_eva_lead;
      } else if (pct < 62) {
        status.textContent = pack.scale_balanced;
      } else {
        status.textContent = pack.scale_user_lead;
      }
    }
  }

  function resetDebate(topicIdx = debateTopicIndex) {
    const pack = t();
    debateTopicIndex = topicIdx % pack.debates.length;
    const scenario = pack.debates[debateTopicIndex];
    debateStep = 0;
    debateFinished = false;
    debateBalance = 34;
    debateLogItems = [{ type: "eva", text: scenario.opening }];
    renderDebate();
  }

  function renderDebate() {
    const pack = t();
    const scenario = pack.debates[debateTopicIndex];
    const topicsEl = $("#debateTopics");
    const logEl = $("#debateLog");
    const actionsEl = $("#debateActions");
    const roundBadge = $("#debateRoundBadge");
    const stopBtn = $("#btnDebateStop");

    if (topicsEl) {
      topicsEl.innerHTML = pack.debates
        .map(
          (d, i) =>
            `<button type="button" class="mini-pill ${i === debateTopicIndex ? "is-active" : ""}" data-debate-topic="${i}">/debate ${escapeHtml(d.short)}</button>`
        )
        .join("");
      topicsEl.querySelectorAll("[data-debate-topic]").forEach((btn) => {
        btn.addEventListener("click", () => resetDebate(Number(btn.dataset.debateTopic)));
      });
    }

    if (roundBadge) {
      roundBadge.textContent = debateFinished
        ? pack.verdict_done_badge
        : pack.round_tpl.replace("{r}", String(Math.min(3, debateStep + 1)));
    }
    if (stopBtn) stopBtn.disabled = debateFinished;

    const lastVerdict = debateLogItems.find((e) => e.type === "verdict");
    updateLogicScale(lastVerdict ? lastVerdict.verdict.score : null);

    if (logEl) {
      logEl.innerHTML = debateLogItems
        .map((entry) => {
          if (entry.type === "eva") {
            return `<div class="bubble bubble-eva"><span class="bubble-label">${escapeHtml(pack.eva_label)}</span><div>${escapeHtml(entry.text)}</div></div>`;
          }
          if (entry.type === "user") {
            return `<div class="bubble bubble-user"><span class="bubble-label">${escapeHtml(pack.user_label)}</span><div>${escapeHtml(entry.text)}</div></div>`;
          }
          const v = entry.verdict;
          return `
            <div class="verdict-card">
              <div class="verdict-head">
                <span class="verdict-title">${escapeHtml(pack.una_verdict_title)}</span>
                <span class="score-pill">${v.score} / 100</span>
              </div>
              <div class="score-bar-track"><div class="score-bar-fill" style="width:${v.score}%"></div></div>
              <div class="fallacy-row">${v.fallacies.map((f) => `<span class="fallacy-chip">${escapeHtml(f)}</span>`).join("")}</div>
              <p class="verdict-body">${escapeHtml(v.body)}</p>
              <div class="insight-box"><strong>${escapeHtml(pack.insight_prefix)}</strong>${escapeHtml(v.insight)}</div>
            </div>
          `;
        })
        .join("");
    }

    if (actionsEl) {
      if (debateFinished) {
        actionsEl.innerHTML = `<button type="button" class="rebuttal-btn" id="btnReplayDebate">${escapeHtml(pack.replay_debate)}</button>`;
        const rep = $("#btnReplayDebate");
        if (rep) rep.addEventListener("click", () => resetDebate(debateTopicIndex));
      } else {
        const currentRound = scenario.rounds[debateStep];
        actionsEl.innerHTML = currentRound.choices
          .map(
            (ch, idx) =>
              `<button type="button" class="rebuttal-btn" data-choice="${idx}">${escapeHtml(ch.label)}</button>`
          )
          .join("");
        actionsEl.querySelectorAll("[data-choice]").forEach((btn) => {
          btn.addEventListener("click", () => handleDebateChoice(Number(btn.dataset.choice)));
        });
      }
    }
  }

  function handleDebateChoice(choiceIdx) {
    if (debateFinished) return;
    const scenario = t().debates[debateTopicIndex];
    const choice = scenario.rounds[debateStep].choices[choiceIdx];
    debateBalance = choice.balance || debateBalance;
    debateLogItems.push({ type: "user", text: choice.label });
    if (choice.verdict) {
      debateLogItems.push({ type: "verdict", verdict: choice.verdict });
      debateFinished = true;
    } else {
      debateLogItems.push({ type: "eva", text: choice.eva });
      debateStep += 1;
    }
    renderDebate();
  }

  function stopDebateEarly() {
    if (debateFinished) return;
    const scenario = t().debates[debateTopicIndex];
    debateLogItems.push({ type: "user", text: "/stop" });
    debateLogItems.push({ type: "verdict", verdict: scenario.earlyVerdict });
    debateFinished = true;
    renderDebate();
  }

  /* ========================================================================
     6. Sister Diary Peek — Darkroom Read-Only X-Ray Lens
     ======================================================================== */
  function renderDiary() {
    const pack = t();
    const data = pack.diary_views[diaryView] || pack.diary_views["eva-peeks-una"];
    const grid = $("#diaryGrid");
    if (!grid) return;
    grid.innerHTML = `
      <div class="diary-pane pane-vault">
        <span class="pane-kicker">${escapeHtml(data.vault_kicker)}</span>
        <div class="vault-record">${escapeHtml(data.record)}</div>
        <div class="darkroom-strip" id="darkroomStrip" role="button" tabindex="0" aria-label="${escapeHtml(pack.darkroom_prompt)}">
          <div class="darkroom-veil">
            <span>${escapeHtml(pack.darkroom_prompt)}</span>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          </div>
          <div class="darkroom-secret">${escapeHtml(data.secret)}</div>
        </div>
        <span class="readonly-flag">${escapeHtml(pack.readonly_tag)}</span>
      </div>
      <div class="diary-pane ${data.reaction_tone === "eva" ? "pane-reaction-eva" : "pane-reaction-una"}">
        <span class="pane-kicker">${escapeHtml(data.reaction_kicker)}</span>
        <p class="reaction-text">${escapeHtml(data.reaction)}</p>
      </div>
    `;

    const strip = $("#darkroomStrip");
    if (strip) {
      strip.addEventListener("pointermove", (e) => {
        if (strip.classList.contains("is-revealed")) return;
        const rect = strip.getBoundingClientRect();
        strip.style.setProperty("--lx", `${(e.clientX - rect.left).toFixed(1)}px`);
        strip.style.setProperty("--ly", `${(e.clientY - rect.top).toFixed(1)}px`);
        strip.classList.add("is-probing");
      });
      strip.addEventListener("pointerleave", () => {
        strip.classList.remove("is-probing");
      });
      const toggleReveal = () => strip.classList.toggle("is-revealed");
      strip.addEventListener("click", toggleReveal);
      strip.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          toggleReveal();
        }
      });
    }
  }

  function renderCommands() {
    const grid = $("#cmdGrid");
    if (!grid) return;
    grid.innerHTML = t()
      .commands.map(
        (c, idx) => `
        <article class="cmd-card edge-panel ${c.hero ? "is-hero-cmd" : ""}" data-edge="${idx === 0 ? "eva" : idx === 1 ? "una" : "neutral"}">
          <div class="cmd-top">
            <code class="cmd-code">${escapeHtml(c.cmd)}</code>
            <span class="cmd-badge">${escapeHtml(c.badge)}</span>
          </div>
          <p class="cmd-desc">${escapeHtml(c.desc)}</p>
        </article>
      `
      )
      .join("");
  }

  function applyLang(lang) {
    currentLang = I18N[lang] ? lang : "en";
    const pack = t();
    document.documentElement.lang = pack.html_lang;

    $$(".lang-btn").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.lang === currentLang);
    });

    $$("[data-i18n]").forEach((el) => {
      const k = el.dataset.i18n;
      if (pack[k] !== undefined) el.textContent = pack[k];
    });
    $$("[data-i18n-html]").forEach((el) => {
      const k = el.dataset.i18nHtml;
      if (pack[k] !== undefined) el.innerHTML = pack[k];
    });

    renderCatDeck();
    resetDebate(debateTopicIndex);
    renderDiary();
    renderCommands();
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function bindEvents() {
    $$(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => applyLang(btn.dataset.lang));
    });

    $$("[data-set-soul]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        setSoul(el.dataset.setSoul, { x: e.clientX, y: e.clientY });
      });
    });

    $$("[data-card-soul]").forEach((card) => {
      card.addEventListener("click", (e) => {
        setSoul(card.dataset.cardSoul, { x: e.clientX, y: e.clientY });
      });
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          const rect = card.getBoundingClientRect();
          setSoul(card.dataset.cardSoul, { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 });
        }
      });
    });

    // Keyboard shortcut 'S' cycles Dual Vernier -> Eva -> Una with optical wipe
    document.addEventListener("keydown", (e) => {
      if (e.target && ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
      if (e.key.toLowerCase() === "s" && !e.metaKey && !e.ctrlKey && !e.altKey) {
        const order = ["clash", "eva", "una"];
        setSoul(order[(order.indexOf(currentSoul) + 1) % order.length]);
      }
    });

    // Theater tabs
    $$(".theater-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.tab;
        $$(".theater-tab").forEach((b) => {
          const active = b.dataset.tab === target;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });
        $$(".theater-panel").forEach((panel) => {
          const active = panel.id === `panel-${target}`;
          panel.classList.toggle("is-active", active);
          panel.hidden = !active;
        });
      });
    });

    // Cyber-Cat Deck controls
    $$("[data-cat-soul]").forEach((btn) => {
      btn.addEventListener("click", () => {
        catSoul = btn.dataset.catSoul;
        syncCatSoulButtons();
        renderCatDeck();
      });
    });

    const btnForage = $("#btnForageDraw");
    if (btnForage) {
      btnForage.addEventListener("click", () => advanceCatDeck(1));
    }

    // Debate /stop
    const btnStop = $("#btnDebateStop");
    if (btnStop) btnStop.addEventListener("click", stopDebateEarly);

    // Sister Diary toggle
    $$("[data-diary-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        diaryView = btn.dataset.diaryView;
        $$("[data-diary-view]").forEach((b) => b.classList.toggle("is-active", b === btn));
        renderDiary();
      });
    });

    // Deploy tabs & copy
    $$(".deploy-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const key = tab.dataset.deploy;
        $$(".deploy-tab").forEach((b) => {
          const active = b === tab;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });
        const codeEl = $("#deployCode");
        if (codeEl && DEPLOY_SNIPPETS[key]) codeEl.textContent = DEPLOY_SNIPPETS[key];
      });
    });

    const copyBtn = $("#btnCopyDeploy");
    if (copyBtn) {
      copyBtn.addEventListener("click", async () => {
        const text = ($("#deployCode") || {}).textContent || "";
        try {
          await navigator.clipboard.writeText(text);
          showToast(t().copied_toast);
        } catch {
          showToast(t().copied_toast);
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    curtain.init();
    bindEdgeTracking();
    bindEvents();
    setSoul("clash", { skipWipe: true });
    applyLang("en");
  });
})();
