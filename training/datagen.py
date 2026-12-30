"""Training-data generator: specs, checks, review files, merge. Stdlib only.

Merge (after review):  py -3.12 training/datagen.py merge
Reads  data/datagen/*.jsonl (drafts) and data/datagen/*.csv (reviewed)
Writes data/train/train.jsonl, data/train/val.jsonl, data/datagen/derived_b.csv
"""
import csv, json, random, re, sys, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from app.services.context import SHARED_TRANSLATION_SYSTEM_PROMPT, build_context_prompt, validate_jsonl

REGISTERS = ('classic_fantasy', 'modern_scifi')
PER_REGISTER = {'address': 73, 'term': 55, 'switch': 37, 'noise': 37, 'neutral': 37, 'style': 73}
TRAIN_ROWS = {'address': 120, 'term': 90, 'switch': 30, 'noise': 30, 'neutral': 30, 'style': 60}
TYPE_NAME = {'address': 'address-contrast', 'term': 'term-contrast', 'switch': 'mid-chunk address switch',
             'noise': 'noise or conflicting previous', 'neutral': 'unknown info → neutral', 'style': 'hand-edited style'}

def pairs(text):
    return {en: (a, b) for en, a, b in (item.split('=')[0:1] + item.split('=')[1].split('/') for item in text.split(';'))}

TERMS = {
 'classic_fantasy': pairs('watchtower=tháp canh/vọng lâu;sigil=ấn ký/phù hiệu;wardstone=đá hộ mệnh/thạch trấn;rune=cổ tự/chữ rune;grimoire=ma thư/sách phép;dragonglass=thủy tinh rồng/long thạch;citadel=thành trì/pháo đài;relic=thánh tích/di vật;portal=cổng dịch chuyển/cổng không gian;mana well=giếng ma lực/suối phép;oathblade=kiếm thề/thệ kiếm;moonstone=đá mặt trăng/nguyệt thạch;griffin=điểu sư/sư tử đầu chim;lich=vu yêu/xác pháp sư;amulet=bùa đeo/hộ phù;necromancer=chiêu hồn sư/pháp sư gọi hồn'),
 'modern_scifi': pairs('reactor=lò phản ứng/lò năng lượng;starship=tàu vũ trụ/phi thuyền;beacon=đèn hiệu/hải đăng;shield=lá chắn/khiên chắn;hull=vỏ tàu/thân tàu;cryopod=khoang ngủ đông/kén đông lạnh;android=người máy/sinh hóa nhân;warp gate=cổng nhảy/cổng gấp không gian;data shard=mảnh dữ liệu/tinh thể dữ liệu;plasma rifle=súng plasma/súng điện tương;nanites=vi máy/máy nano;orbital station=trạm quỹ đạo/trạm không gian;hyperlane=siêu lộ/tuyến siêu không gian;exosuit=giáp trợ lực/giáp ngoại cốt;terraformer=máy cải tạo địa hình/máy kiến tạo hành tinh;thruster=động cơ đẩy/ống phản lực'),
}
# self/other: (speaker gender, listener gender, relation told to the English writer)
FORMS = {
 'ta/ngươi': ('', '', 'The speaker is proud and talks down to the listener.'),
 'tôi/ngài': ('', '', 'The speaker politely addresses a person of higher rank.'),
 'tôi/cậu': ('', '', 'The two are friends or colleagues of the same age.'),
 'thần/bệ hạ': ('', '', 'The speaker is a subject talking to their monarch.'),
 'thiếp/chàng': ('nữ', 'nam', 'A wife is talking to the man she loves.'),
 'anh/em': ('nam', 'nữ', 'A man is talking to his girlfriend or younger sister.'),
 'em/anh': ('nữ', 'nam', 'A young woman is talking to her boyfriend or older brother.'),
 'cháu/chú': ('', 'nam', 'A young person is talking to a man of their uncle\'s age.'),
 'tôi/anh': ('', 'nam', 'The speaker talks to an adult man they know a little.'),
 'tôi/cô': ('', 'nữ', 'The speaker talks to an adult woman they know a little.'),
}
NATIVE = {'classic_fantasy': ['ta/ngươi', 'tôi/ngài', 'thần/bệ hạ', 'thiếp/chàng'],
          'modern_scifi': ['tôi/cậu', 'tôi/anh', 'tôi/cô', 'anh/em', 'em/anh', 'cháu/chú', 'tôi/ngài']}
PROTECT = ['chúng ta', 'người ta', 'chúng tôi', 'tôi luyện', 'anh hùng', 'anh dũng', 'tinh anh', 'cô đơn', 'cô độc', 'cô lập',
           'chú ý', 'chăm chú', 'câu thần chú', 'thần chú', 'tinh thần', 'thần linh', 'vị thần', 'thần kỳ', 'thần bí', 'thần thánh']
GENDERED = ['anh ta', 'cô ta', 'hắn', 'ông ta', 'bà ta', 'anh ấy', 'cô ấy', 'ông ấy', 'bà ấy', 'nàng', 'chàng', 'gã', 'y thị']
TOPICS = ['a warning about the weather', 'a quiet confession', 'haggling over a price', 'saying goodbye', 'teaching a skill',
 'asking for forgiveness', 'planning a journey', 'sharing a meal', 'tending an injury', 'refusing an order', 'offering a gift',
 'keeping a secret', 'mourning a friend', 'celebrating a small victory', 'waking someone up', 'doubting a rumor', 'returning home',
 'making a promise', 'arguing about money', 'admiring a view', 'being afraid of the dark', 'asking for directions',
 'explaining an old custom', 'complaining about tired feet', 'inviting someone to stay', 'admitting a mistake']
EXAMPLES = [
 'I kept your seat by the fire. Sit down before the soup goes cold.',
 'Do you remember the song my mother sang? I can only recall the first line, and it bothers me.',
 'Take the lantern with you. If you are not back by midnight, I will come looking.',
 'I never said it was safe. I said it was the only road we had.',
 'Why did you keep the letter all these years? I thought you had burned it.',
 'Hold still while I tie this. You are bleeding more than you admit.',
 'Three coins is all I can spare. You may take them or walk away.',
 'When I was small, I believed the stars could hear us. Perhaps you still do.',
 'Please stay until morning. The house is too quiet when I am alone in it.',
 'You were right about him. I should have listened the first time.',
]
NARRATION_EXAMPLES = ['Rain had not stopped for three days. The road to the valley was now a brown river.',
 'The lamps went out one by one. Somewhere below, a door closed.']
TRIGGERS = ['Then {L} noticed the stolen seal in the hand of {S}.', 'At that moment {L} learned that {S} had lied all along.',
            'Just then {S} saw the old scar on the wrist of {L}.', 'A messenger arrived and revealed the true name of {L} to {S}.']
PREVIOUS_LINES = ['I will not wait for you.', 'You should not have come.', 'I trust you with this.']
CUES = [('{S} told {L}.', '{S} nói với {L}.'), ('{S} said to {L}.', '{S} bảo {L}.'), ('{S} murmured to {L}.', '{S} khẽ nói với {L}.')]

# ---------- specs ----------
def make_name(rng, gender, blocked):
    head = ['Al', 'Bre', 'Cor', 'Da', 'El', 'Fen', 'Gal', 'Har', 'Il', 'Jo', 'Ke', 'Lu', 'Ma', 'Ne', 'Or', 'Pel', 'Ro', 'Sa', 'Tor', 'Ul', 'Va', 'Wil', 'Yu', 'Zan']
    tail = ['dan', 'ric', 'mir', 'ven', 'lan', 'gar', 'bert', 'mon'] if gender == 'nam' else ['ra', 'lia', 'wen', 'na', 'ssa', 'lin', 'mi', 'dra']
    while True:
        name = rng.choice(head) + rng.choice(tail)
        if name.casefold() not in blocked:
            return name

def pick_forms(rng, register, exclude=None, genders=None):
    other_register = REGISTERS[1 - REGISTERS.index(register)]
    pool = NATIVE[other_register] if rng.random() < 0.15 else NATIVE[register]  # ~15% off-pattern
    def fits(f):
        sg, lg, _ = FORMS[f]
        if genders and ((sg and sg != genders[0]) or (lg and lg != genders[1])):
            return False
        return not exclude or f.split('/')[1] != exclude.split('/')[1]
    options = [f for f in pool if fits(f)] or [f for f in FORMS if fits(f)]
    return rng.choice(options)

def baseline_names(path=ROOT / 'data' / 'eval' / 'baseline30.jsonl'):
    blocked = {'kael', 'lyra', 'mara', 'iris'}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.strip():
            for c in json.loads(line)['context'].get('characters', []):
                blocked.add(c.split('(')[0].strip().casefold())
    return blocked

def build_units(seed=1):
    """One unit = one thing to review. address/term units become two rows at merge."""
    rng, blocked, units = random.Random(seed), baseline_names(), []
    for register in REGISTERS:
        for kind, count in PER_REGISTER.items():
            for i in range(count):
                forms = pick_forms(rng, register)
                sg, lg, _ = FORMS[forms]
                sg, lg = sg or rng.choice(['nam', 'nữ']), lg or rng.choice(['nam', 'nữ'])
                term = rng.choice(list(TERMS[register]))
                vi = list(TERMS[register][term])
                rng.shuffle(vi)
                unit = {'kind': kind, 'register': register, 'forms': forms, 'genders': [sg, lg],
                        'speaker': make_name(rng, sg, blocked), 'listener': make_name(rng, lg, blocked),
                        'term': term, 'vi': vi[0], 'vi_b': vi[1], 'topic': rng.choice(TOPICS), 'tagged': rng.random() < 0.5,
                        'cue': rng.randrange(len(CUES)), 'variant': i % 2}
                if unit['speaker'] == unit['listener']:
                    unit['listener'] += 'n'
                if kind == 'address':
                    unit['forms_b'] = pick_forms(rng, register, exclude=forms, genders=(sg, lg))
                if kind == 'switch':
                    unit['forms_b'] = pick_forms(rng, register, exclude=forms, genders=(sg, lg))
                    unit['trigger'] = rng.choice(TRIGGERS)
                if kind == 'noise':
                    if unit['variant']:
                        unit['forms_b'] = pick_forms(rng, register, exclude=forms, genders=(sg, lg))
                        unit['prev_line'] = rng.choice(PREVIOUS_LINES)
                    else:
                        noise = rng.choice([t for t in TERMS[register] if t != term])
                        unit['noise_term'], unit['noise_vi'] = noise, TERMS[register][noise][0]
                units.append(unit)
    rng.shuffle(units)
    for n, unit in enumerate(units):
        unit['id'] = f's{seed}-{n:04d}'
    return units

def narration_only(unit):
    return unit['kind'] == 'neutral' or (unit['kind'] == 'style' and unit['variant'] == 1)

# ---------- prompts ----------
def english_messages(unit, rng):
    register = 'classic fantasy' if unit['register'] == 'classic_fantasy' else 'science fiction'
    plain = 'Plain English on one line. No quotation marks, no semicolons, no labels.'
    if narration_only(unit):
        who = 'about one unknown person, called "the stranger" or "they", never "he" or "she"' if unit['kind'] == 'neutral' else 'describing a place or an action'
        ask = f'Write 2 short sentences of {register} narration {who}. Include the word "{unit["term"]}". No names. {plain}'
        history = [(f'Write 2 short sentences of narration. {plain}', rng.choice(NARRATION_EXAMPLES))]
    else:
        ask = (f'Story: {register}. {FORMS[unit["forms"]][2]} Situation: {unit["topic"]}. The speaker says 2 short sentences to the listener, '
               'using "I" and "you".' + ('' if unit.get('no_term') else f' Include the word "{unit["term"]}".') + f' No names. {plain}')
        history = [(f'Write 2 short sentences one person says to another. {plain}', e) for e in rng.sample(EXAMPLES, 2)]
    messages = []
    for user, answer in history:
        messages += [{'role': 'user', 'content': user}, {'role': 'assistant', 'content': answer}]
    return messages + [{'role': 'user', 'content': ask}]

def example_turn(forms, register):
    a, b = forms.split('/')
    source = 'I will open the gate for you. Do not make me regret it.'
    target = f'{a.capitalize()} sẽ mở cổng cho {b}. Đừng khiến {a} phải hối hận.'
    prompt = build_context_prompt(source, register=register, characters=[], address=f'A>B = {forms}', terms=[])
    return [{'role': 'user', 'content': prompt}, {'role': 'assistant', 'content': target}]

def translation_messages(source, register, address=None, terms=(), forms=None):
    messages = [{'role': 'system', 'content': SHARED_TRANSLATION_SYSTEM_PROMPT}]
    if forms:  # show another card first, then this card, so the card decides the pronouns
        messages += example_turn('tôi/cậu' if forms != 'tôi/cậu' else 'ta/ngươi', register) + example_turn(forms, register)
    prompt = build_context_prompt(source, register=register, characters=[], address=address, terms=list(terms))
    return messages + [{'role': 'user', 'content': prompt}]

# ---------- checks ----------
def nfc(text):
    return unicodedata.normalize('NFC', text).casefold()

def has(text, word, protect=True):
    t = nfc(text)
    if protect:
        for compound in PROTECT:
            if nfc(compound) != nfc(word):
                t = t.replace(nfc(compound), '_')
    return re.search(rf'(?<!\w){re.escape(nfc(word))}(?!\w)', t) is not None

def shape_issues(text):
    issues = []
    if not text:
        issues.append('empty')
    if '\n' in text or re.search(r'[*_#\[\]|]', text) or re.match(r'^[\w ]{1,20}(>[\w ]{1,20})?:', text):
        issues.append('markdown, label or several lines')
    if any(c.isalpha() and 'LATIN' not in unicodedata.name(c, '') for c in text):
        issues.append('non-Latin letters')
    return issues

def opener(text, unit):
    # narration about "the stranger" naturally starts alike, so compare more words there
    return ' '.join(text.casefold().split()[:5 if narration_only(unit) else 3])

def english_issues(text, unit, seen, openers):
    issues = shape_issues(text)
    if any(c.isalpha() and ord(c) > 127 for c in text):
        issues.append('not English')
    if not unit.get('no_term') and not re.search(rf'\b{re.escape(unit["term"])}(s|es)?\b', text, re.I):
        issues.append('term missing')
    if not 6 <= len(text.split()) <= 60:
        issues.append('length')
    if ';' in text:
        issues.append('semicolon')
    if unit['kind'] == 'neutral' and re.search(r'\b(he|she|him|his|her|hers|i|you)\b', text, re.I):
        issues.append('gender or dialogue in neutral narration')
    if not narration_only(unit) and not re.search(r'\byour?\b', text, re.I):
        issues.append('no "you"')
    if text.casefold() in seen:
        issues.append('duplicate')
    if openers[opener(text, unit)] >= 6:
        issues.append('repeated opening')
    return issues

def required_forms(english, forms):
    a, b = forms.split('/')
    return ([a] if re.search(r'\b(I|me|my)\b', english) else []) + ([b] if re.search(r'\byour?\b', english, re.I) else [])

def vietnamese_issues(text, english, must, must_not=()):
    issues = shape_issues(text)
    if len(text.split()) > 2.2 * len(english.split()) + 8:
        issues.append('too long')
    missing = [w for w in must if not has(text, w)]
    if missing:
        issues.append(f'missing {missing}')
    found = [w for w in must_not if has(text, w)]
    if found:
        issues.append(f'forbidden {found}')
    return issues

def clean(text, english=False):
    """Salvage typical chat-model wrapping instead of throwing the whole line away."""
    text = re.sub(r'\([^()]*\)', ' ', text)  # stage directions, glosses
    lines = [l.strip(' *_#-') for l in text.split('\n')]
    lines = [l for l in lines if l and not l.endswith(':')]
    text = lines[0].replace('*', '') if lines else ''
    text = re.sub(r'^(?:[A-Z]\w+|[Ss]peaker|[Ll]istener)(?:\s*>\s*\w+)?:\s*', '', text)
    if text[:1] in '"“':
        quoted = re.findall(r'["“]([^"“”]+)["”]', text)
        text = ' '.join(quoted) if quoted else text
    text = text.strip(' "“”')
    if english:
        text = re.sub(r'\s*;\s*(\w)', lambda m: '. ' + m.group(1).upper(), text)
    return re.sub(r'\s+([,.!?;:])', r'\1', ' '.join(text.split()))

def localise(text, card_terms):
    """Put the glossary word in when the model left the English term untranslated."""
    for line in card_terms:
        en, vi = line.split(' = ')
        text = re.sub(rf'(?<!\w){re.escape(en)}(es|s)?(?!\w)', vi, text, flags=re.I)
    return text

LOG = []  # every failed attempt, so rejections can be diagnosed

# ---------- generation ----------
def generate_unit(unit, chat, rng, seen, openers):
    """chat(messages, temperature, max_tokens) -> str. Returns a draft or None."""
    def attempt(make, check, temps, stage):
        text, issues = '', ['not run']
        for temp in temps:
            raw = make(temp)
            text = clean(raw, english=stage == 'english')
            issues = check(text)
            if not issues:
                break
            LOG.append({'id': unit['id'], 'stage': stage, 'issues': issues, 'raw': raw})
        return text, issues

    register, kind = unit['register'], unit['kind']
    def english_line(forms, **extra):
        probe = {**unit, 'forms': forms, **extra}
        return attempt(lambda t: chat(english_messages(probe, rng), t, 90),
                       lambda x: english_issues(x, probe, seen, openers), (0.7, 0.9, 1.0), 'english')
    english, issues = english_line(unit['forms'])
    if issues:
        return None
    seen.add(english.casefold())
    openers[opener(english, unit)] += 1
    term_line = f'{unit["term"]} = {unit["vi"]}'
    forms = None if narration_only(unit) else unit['forms']
    address = None if forms is None else f'A>B = {forms}'
    terms = [term_line]
    if 'noise_term' in unit:
        terms.append(f'{unit["noise_term"]} = {unit["noise_vi"]}')

    def translate(source, card, card_terms, must, must_not=()):
        a = None if card is None else f'A>B = {card}'
        return attempt(lambda t: localise(chat(translation_messages(source, register, a, card_terms, card), t, 160), card_terms),
                       lambda x: vietnamese_issues(x, source, must, must_not), (0.3, 0.6, 0.8), 'translation')

    must = [unit['vi']] + (required_forms(english, forms) if forms else [])
    must_not = [unit['noise_vi']] if 'noise_vi' in unit else (GENDERED if kind == 'neutral' else [])
    target, problems = translate(english, forms, terms, must, must_not)
    draft = {**unit, 'en': [english], 'vi_text': [target], 'must': must, 'must_not': must_not, 'previous': None}

    if kind == 'switch':
        second, bad = english_line(unit['forms_b'], no_term=True,
                                   topic='reacting to a discovery that changes everything between them')
        if bad:
            return None
        seen.add(second.casefold())
        trigger = unit['trigger'].format(S=unit['speaker'], L=unit['listener'])
        mid, mid_bad = translate(trigger, None, [], [unit['speaker'], unit['listener']])
        must2 = required_forms(second, unit['forms_b'])
        target2, bad2 = translate(second, unit['forms_b'], [term_line], must2)
        draft.update(en=[english, trigger, second], vi_text=[target, mid, target2], must=sorted(set(must + must2)))
        problems += mid_bad + bad2

    if kind == 'noise' and unit['variant']:
        line = unit['prev_line']
        previous, bad = translate(line, unit['forms_b'], [], required_forms(line, unit['forms_b']))
        if bad:
            return None
        draft['previous'] = previous
    draft['problems'] = problems
    return draft

def card_note(d):
    parts = [d['forms'] if not narration_only(d) else 'lời dẫn', f'{d["term"]} = {d["vi"]}']
    if d['kind'] == 'switch':
        parts.insert(1, 'đoạn 3: ' + d['forms_b'])
    if d['problems']:
        parts.append('CHECK: ' + '; '.join(d['problems']))
    return ' | '.join(parts)

def write_batch(drafts, folder, label):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    drafts_path, csv_path = folder / f'{label}_drafts.jsonl', folder / f'{label}_review.csv'
    drafts_path.write_text(''.join(json.dumps(d, ensure_ascii=False) + '\n' for d in drafts), encoding='utf-8')
    with csv_path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['id', 'status', 'edited_source', 'edited_target', 'notes'])
        for d in drafts:
            writer.writerow([d['id'], 'pending', ' || '.join(d['en']), ' || '.join(d['vi_text']), card_note(d)])
    log_path = folder / f'{label}_attempts.log'
    log_path.write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in LOG), encoding='utf-8')
    reasons = Counter(i for x in LOG if x['stage'] == 'english' for i in x['issues'])
    print('lý do loại câu tiếng Anh:', dict(reasons.most_common(6)))
    return drafts_path, csv_path, log_path

# ---------- merge ----------
def swap_words(text, mapping):
    """Single-pass whole-word swap that keeps compounds such as 'chúng ta' and capitalisation."""
    lookup = {nfc(k): v for k, v in mapping.items()}
    keep = [c for c in PROTECT if nfc(c) not in lookup]
    pattern = '|'.join(re.escape(w) for w in sorted(keep + list(mapping), key=len, reverse=True))
    def repl(m):
        found = m.group(0)
        new = lookup.get(nfc(found))
        if new is None:
            return found
        return new[0].upper() + new[1:] if found[0].isupper() else new
    return re.sub(rf'(?<!\w)(?:{pattern})(?!\w)', repl, unicodedata.normalize('NFC', text), flags=re.I)

def make_row(d, vi_parts, forms, vi_term, suffix, must, must_not):
    S, L, narr = d['speaker'], d['listener'], narration_only(d)
    pronoun = {('classic_fantasy', 'nam'): 'hắn', ('classic_fantasy', 'nữ'): 'nàng', ('modern_scifi', 'nam'): 'anh', ('modern_scifi', 'nữ'): 'cô'}
    context = {}
    if not narr:
        context['characters'] = [f'{n} ({g}, {pronoun[d["register"], g]})' for n, g in zip((S, L), d['genders'])]
        context['address'] = f'{S}>{L} = {forms}' + (f'; sau biến cố: {d["forms_b"]}' if d['kind'] == 'switch' else '')
    context['terms'] = [f'{d["term"]} = {vi_term}']
    if 'noise_term' in d:
        context['terms'].append(f'{d["noise_term"]} = {d["noise_vi"]}')
    if d['previous']:
        context['previous'] = d['previous']
    tag = f'[{S}>{L}] ' if d['tagged'] and not narr else ''
    cue_en, cue_vi = ('', '') if (d['tagged'] or narr) else (' ' + c.format(S=S, L=L) for c in CUES[d['cue']])
    if narr:
        source, target = d['en'][0], vi_parts[0]
    elif d['kind'] == 'switch':
        source = f'{tag}"{d["en"][0]}"{cue_en} {d["en"][1]} {tag}"{d["en"][2]}"'
        target = f'"{vi_parts[0]}"{cue_vi} {vi_parts[1]} "{vi_parts[2]}"'
    else:
        source, target = f'{tag}"{d["en"][0]}"{cue_en}', f'"{vi_parts[0]}"{cue_vi}'
    return {'id': d['id'] + suffix, 'type': TYPE_NAME[d['kind']], 'register': d['register'],
            'pair_id': d['id'] if d['kind'] in ('address', 'term') else None, 'tagged': bool(tag), 'book': 'synthetic-sailor2',
            'split': 'train', 'context': context, 'source': source, 'target': target, 'must': must, 'must_not': must_not}

def rows_for(d, vi_parts):
    """Rows for one approved unit, or (None, reason)."""
    d = {**d, 'en': [clean(x, english=True) for x in d['en']]}
    vi_parts = [clean(x) for x in vi_parts]
    english = ' '.join(d['en'])
    text = ' '.join(vi_parts)
    problems = vietnamese_issues(text, english, d['must'], d['must_not'])
    problems = [p for p in problems if p != 'too long']
    if len(vi_parts) != len(d['en']):
        problems.append('number of || parts changed')
    if problems:
        return None, '; '.join(problems)
    if d['kind'] == 'address':
        a, b = d['forms'].split('/')
        c, e = d['forms_b'].split('/')
        other = swap_words(vi_parts[0], {a: c, b: e})
        must_b = [d['vi']] + required_forms(english, d['forms_b'])
        if other == vi_parts[0] or any(not has(other, w) for w in must_b):
            return None, 'side B could not be derived'
        return [make_row(d, vi_parts, d['forms'], d['vi'], 'a', d['must'], [e] if e != b else []),
                make_row(d, [other], d['forms_b'], d['vi'], 'b', must_b, [b] if b != e else [])], None
    if d['kind'] == 'term':
        other = swap_words(vi_parts[0], {d['vi']: d['vi_b']})
        must_b = [d['vi_b']] + [w for w in d['must'] if w != d['vi']]
        forms = d['forms']
        return [make_row(d, vi_parts, forms, d['vi'], 'a', d['must'], [d['vi_b']]),
                make_row(d, [other], forms, d['vi_b'], 'b', must_b, [d['vi']])], None
    return [make_row(d, vi_parts, d['forms'], d['vi'], '', d['must'], d['must_not'])], None

def merge(folder=ROOT / 'data' / 'datagen', out=ROOT / 'data' / 'train'):
    folder, out = Path(folder), Path(out)
    drafts = {}
    for path in folder.glob('*.jsonl'):
        for line in path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                d = json.loads(line)
                drafts[d['id']] = d
    groups, status_count, problems = [], Counter(), []
    for path in folder.glob('*.csv'):
        if path.name == 'derived_b.csv':
            continue
        with path.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle):
                status = row['status'].strip().lower()
                status_count[status] += 1
                if status not in ('approve', 'edit') or row['id'] not in drafts:
                    continue
                rows, reason = rows_for(drafts[row['id']], [p.strip().strip('"“”') for p in row['edited_target'].split('||')])
                if rows:
                    groups.append(rows)
                else:
                    problems.append(f'{row["id"]}: {reason}')
    random.Random(0).shuffle(groups)
    kind_of = {v: k for k, v in TYPE_NAME.items()}
    taken, train, rest = Counter(), [], []
    for rows in groups:
        key = (rows[0]['register'], kind_of[rows[0]['type']])
        if taken[key] + len(rows) <= TRAIN_ROWS[key[1]]:
            taken[key] += len(rows)
            train += rows
        else:
            rest.append(rows)
    val = []
    for rows in rest:
        if len(val) < 70:
            val += [{**r, 'split': 'val'} for r in rows]
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (('train', train), ('val', val)):
        (out / f'{name}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    with (folder / 'derived_b.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['id', 'address', 'source', 'target'])
        for r in train + val:
            if r['pair_id'] and r['id'].endswith('b'):
                writer.writerow([r['id'], r['context'].get('address', ''), r['source'], r['target']])
    print('review status:', dict(status_count))
    print(f'train {len(train)}/720 | val {len(val)}/70')
    for register in REGISTERS:
        short = {k: n - taken[register, k] for k, n in TRAIN_ROWS.items() if taken[register, k] < n}
        print('  missing', register, short or 'nothing')
    print('rows to fix:', len(problems), *problems[:20], sep='\n  ')
    for name in ('train', 'val'):
        print(name, 'validator errors:', validate_jsonl(out / f'{name}.jsonl')[:5])

if __name__ == '__main__':
    if sys.argv[1:] == ['merge']:
        sys.stdout.reconfigure(encoding='utf-8')
        merge()
    else:
        print(__doc__)
