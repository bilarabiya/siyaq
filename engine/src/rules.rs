
const SAID: &str = "قال قالت قالوا قالا قلت يقول تقول أقول يقولون نقول قائلا قائلة قائلين";
const SPEAK: &str = "قال قالت قالوا قالا قلت قلنا يقول تقول أقول يقولون نقول قل قائلا قائلة قائلين القول قوله قولها أضاف أضافت أضافوا تابع تابعت أردف أردفت صرح صرحت كتب كتبت يتابع يضيف تضيف";
const ME: &str = "أنا انا إني أني اني لي عندي لدي كنت مني معي نفسي يا";
const NEVER: [(&str, &str); 10] = [("بدا", "بدأ"), ("وبدا", "وبدأ"), ("فبدا", "فبدأ"), ("كره", "كرة"), ("الكره", "الكرة"), ("نوى", "نوي"), ("رضى", "رضي"), ("لدي", "لدى"), ("لدى", "لدي"), ("", "")];
const NEAR: usize = 6;
const BEFORE_NOUNS: [&str; 9] = ["مع", "عن", "من", "في", "على", "إلى", "رغم", "بعد", "قبل"];
const VARIANTS: [&str; 9] = ["اثنين", "افريق", "ستراتيج", "ستوديو", "سكتلند", "وروب", "نجليز", "مريك", "يطالي"];

pub struct Choice<'a> {
    pub start: usize,
    pub end: usize,
    pub typed: &'a str,
    pub offered: &'a str,
    pub value: f64,
}

pub fn variant(folded: &str) -> bool {
    VARIANTS.iter().any(|part| folded.contains(part))
}

fn inside(c: char) -> bool {
    matches!(c, '\u{620}'..='\u{65f}')
}

fn runs(text: &[char]) -> Vec<(usize, usize)> {
    let mut found = Vec::new();
    let mut from = None;
    for at in 0..=text.len() {
        match (from, text.get(at).is_some_and(|&c| inside(c))) {
            (None, true) => from = Some(at),
            (Some(start), false) => {
                found.push((start, at));
                from = None;
            }
            _ => {}
        }
    }
    found
}

fn one_of(run: &[char], list: &str, joins: &str) -> bool {
    let word: String = run.iter().collect();
    let has = |word: &str| list.split(' ').any(|x| x == word);
    has(&word) || word.chars().next().is_some_and(|c| joins.contains(c) && has(&word[c.len_utf8()..]))
}

fn split(text: &[char]) -> Vec<(usize, usize)> {
    let mut found = Vec::new();
    let mut from = None;
    for at in 0..=text.len() {
        match (from, text.get(at).is_some_and(|c| !c.is_whitespace())) {
            (None, true) => from = Some(at),
            (Some(start), false) => {
                found.push((start, at));
                from = None;
            }
            _ => {}
        }
    }
    found
}

pub fn family(word: &str) -> Option<(Option<char>, char)> {
    let letters: Vec<char> = word.chars().collect();
    let (join, rest) = match letters.first()? {
        c @ ('و' | 'ف' | 'ل') => (Some(*c), &letters[1..]),
        _ => (None, &letters[..]),
    };
    let head = *rest.first()?;
    let tail: String = rest[1..].iter().collect();
    let known = ["ن", "نه", "نها", "نهم", "نهما", "نني", "ننا", "نك", "نكم", "ني"].contains(&tail.as_str());
    (known && (head == 'أ' || head == 'إ')).then_some((join, head))
}

pub fn that(text: &[char], choice: &Choice, down: f64, up: f64) -> bool {
    let before = &text[..choice.start];
    let words = split(before);
    let last: String = words.last().map_or(String::new(), |&(a, b)| before[a..b].iter().collect());
    if ["سي", "إم", "ام", "بي", "إلا", "ما", "حرف"].contains(&last.as_str()) {
        return false;
    }
    if let Some(&(a, b)) = split(&text[choice.end..]).first() {
        let next: String = text[choice.end..][a..b].iter().collect();
        let next = next.trim_matches(['،', '.', ':']);
        let next = next.strip_prefix("ال").unwrap_or(next);
        if ["شرطية", "نافية", "مخففة", "ناسخة", "مصدرية", "ناصبة", "زائدة"].iter().any(|x| next.starts_with(x)) {
            return false;
        }
    }
    let (join, head) = family(choice.typed).unwrap_or((None, 'أ'));
    if head == 'إ' {
        let edge = before.iter().rev().find(|c| !c.is_whitespace());
        let opened = edge.is_none_or(|&c| "[\"“”«»'‘’(:-–—.؟!…,،؛".contains(c) || c.is_numeric());
        let near = words.len().saturating_sub(14);
        let from = words.get(near).map_or(0, |w| w.0);
        let spoken = runs(&before[from..]).iter().any(|&(a, b)| one_of(&before[from..][a..b], SPEAK, "وف"));
        return !opened && !spoken && choice.value > if join == Some('و') { down + 1.5 } else { down };
    }
    choice.value > if said(before, |word| ["أن", "إن", "ان"].contains(&word)).is_some_and(|words| words <= NEAR) { -0.5 } else { up }
}

fn said(before: &[char], that: fn(&str) -> bool) -> Option<usize> {
    let from = before.iter().rposition(|c| ".؟!".contains(*c)).map_or(0, |at| at + 1);
    let clause = &before[from..];
    let all = runs(clause);
    let at = all.iter().rposition(|&(a, b)| one_of(&clause[a..b], SAID, "وف"))?;
    let free = !all[at + 1..].iter().any(|&(a, b)| {
        let word: String = clause[a..b].iter().collect();
        that(&word) || word.strip_prefix(['و', 'ف', 'ل']).is_some_and(that)
    });
    free.then(|| split(&clause[all[at].1..]).len())
}

pub fn after_said(before: &[char], typed: &str, offered: &str) -> Option<String> {
    let Some((join @ (None | Some('و' | 'ف')), 'أ')) = family(offered) else { return Some(offered.to_string()) };
    if !typed.starts_with(['ا', 'و', 'ف']) || typed.contains('إ') {
        return Some(offered.to_string());
    }
    let last = split(before).last().map_or(String::new(), |&(a, b)| before[a..b].iter().collect());
    if BEFORE_NOUNS.contains(&last.as_str()) {
        return Some(offered.to_string());
    }
    match said(before, |word| family(&word.replacen('ا', "أ", 1)).is_some_and(|(join, _)| join.is_none())) {
        None => Some(offered.to_string()),
        Some(words) if words <= NEAR => {
            let tail: String = offered.chars().skip(1 + join.is_some() as usize).collect();
            Some(join.into_iter().chain(['إ']).chain(tail.chars()).collect())
        }
        Some(_) => None,
    }
}

fn about_me(run: &[char]) -> bool {
    let size = run.len();
    one_of(run, ME, "وف") || size >= 5 && "تيأ".contains(run[0]) && run[size - 2..] == ['ن', 'ي'] && run[1..size - 2].iter().all(|c| matches!(c, '\u{620}'..='\u{64a}'))
}

pub fn allow(text: &[char], choice: &Choice, typed_times: f64, offered_times: f64, line: f64) -> bool {
    let (w, o) = (choice.typed, choice.offered);
    if NEVER.contains(&(w, o)) {
        return false;
    }
    let end = |c: &char| ".؟?!:؛\"“”«»\n".contains(*c);
    let left = &text[text[..choice.start].iter().rposition(end).map_or(0, |at| at + 1)..choice.start];
    let right = &text[choice.end..text[choice.end..].iter().position(end).map_or(text.len(), |at| choice.end + at)];
    let clause: Vec<char> = left.iter().chain(&[' ']).chain(right).copied().collect();
    let size = split(&clause).len();
    if ["علي", "إلي", "وعلي", "وإلي"].contains(&w) && (size < 8 && w.contains('إ') || runs(&clause).iter().any(|&(a, b)| about_me(&clause[a..b]))) {
        return false;
    }
    let core = if w.chars().count() > 4 { w.trim_start_matches(['و', 'ف']) } else { w };
    let skip = w.chars().count() - core.chars().count();
    let alone = left.iter().all(|c| c.is_whitespace() || *c == '،');
    if core.starts_with('ا') && o.chars().nth(skip) == Some('أ') && !w.ends_with('ة') && alone && offered_times < 8.0 * typed_times {
        return false;
    }
    if w.ends_with('ه') && o.ends_with('ة') && typed_times * 30.0 > offered_times && size < 8 {
        return false;
    }
    choice.value > if size < 7 { line + 0.8 } else { line }
}

