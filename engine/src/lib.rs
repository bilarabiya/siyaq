mod json;
mod net;
mod old;
mod rules;
mod text;

use json::Json;
use net::{Net, Spot, Table};
use old::Neighbours;
use rules::Choice;
use std::collections::{BTreeMap, HashMap};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::Mutex;
use text::{fold_all, for_neighbours, for_net, group, letter};

const STEP: usize = 64;
const BESIDE: usize = 16;
const KEPT: usize = 512;

type Window = (Vec<[u8; 16]>, Vec<usize>, Vec<Spot>);

pub struct Mark {
    pub start: usize,
    pub end: usize,
    pub typed: String,
    pub offered: String,
    pub value: f64,
}

pub struct Siyaq {
    net: Net,
    words: HashMap<String, usize>,
    letters: HashMap<char, u8>,
    forms: HashMap<String, Vec<(String, u8)>>,
    old: Neighbours,
    bias: f64,
    weights: Vec<f64>,
    cost: HashMap<String, f64>,
    line: f64,
    down: f64,
    up: f64,
    seen: Mutex<HashMap<Window, Vec<[f32; 4]>>>,
}

fn unzip(data: &[u8]) -> Option<Vec<u8>> {
    if data.len() < 18 || data[..3] != [31, 139, 8] {
        return None;
    }
    let flags = data[3];
    let mut at = 10;
    if flags & 4 != 0 {
        at += 2 + u16::from_le_bytes(data.get(at..at + 2)?.try_into().ok()?) as usize;
    }
    for flag in [8, 16] {
        if flags & flag != 0 {
            at += data.get(at..)?.iter().position(|&b| b == 0)? + 1;
        }
    }
    if flags & 2 != 0 {
        at += 2;
    }
    miniz_oxide::inflate::decompress_to_vec(data.get(at..data.len().checked_sub(8)?)?).ok()
}

fn read_forms(data: &[u8]) -> Option<HashMap<String, Vec<(String, u8)>>> {
    let sets: Vec<Vec<char>> = ["اأإآ", "يى", "هة", "ضظ"].iter().map(|x| x.chars().collect()).collect();
    let mut forms = HashMap::new();
    let (mut at, mut last) = (0, Vec::new());
    let mut next = |size: usize| {
        at += size;
        data.get(at - size..at)
    };
    while let Some(head) = next(2) {
        last.truncate(head[0] as usize);
        last.extend(next(head[1] as usize)?);
        let folded = String::from_utf8(last.clone()).ok()?;
        let letters: Vec<char> = folded.chars().collect();
        let mut list = Vec::new();
        for _ in 0..next(1)?[0] {
            let form = next(2)?;
            let (level, changes) = (form[0], form[1] as usize);
            let mut word = letters.clone();
            for &change in next(changes)? {
                let slot = word.get_mut((change >> 2) as usize)?;
                *slot = *sets[group(*slot)?.0].get((change & 3) as usize)?;
            }
            list.push((word.into_iter().collect(), level));
        }
        forms.insert(folded, list);
    }
    Some(forms)
}

impl Siyaq {
    pub fn new(file: &[u8]) -> Option<Siyaq> {
        let data = unzip(file)?;
        if data.get(..4)? != b"SYQ2" {
            return None;
        }
        let mut at = 24;
        let mut parts = Vec::new();
        for part in 0..5 {
            let size = u32::from_le_bytes(data.get(4 + part * 4..8 + part * 4)?.try_into().ok()?) as usize;
            parts.push(data.get(at..at + size)?);
            at += size;
        }
        let head = Json::read(std::str::from_utf8(parts[0]).ok()?)?;
        let mut tables = HashMap::new();
        let mut body = parts[3];
        let mut take = |size: usize| {
            let (one, rest) = body.split_at_checked(size)?;
            body = rest;
            Some(one)
        };
        let real = |bytes: &[u8]| -> Vec<f32> { bytes.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect() };
        for tensor in head.get("tensors")?.list() {
            let [name, shape, small] = tensor.list() else { return None };
            let shape: Vec<usize> = shape.numbers().iter().map(|x| *x as usize).collect();
            let size: usize = shape.iter().product();
            let rows = if shape.len() > 1 { shape[0] } else { 1 };
            let wide = size / rows.max(1);
            let data = if small.number()? == 1.0 {
                let scale = real(take(rows * 4)?);
                take(size)?.iter().enumerate().map(|(i, &x)| x as i8 as f32 * scale[i / wide]).collect()
            } else {
                real(take(size * 4)?)
            };
            tables.insert(name.text()?.to_string(), Table { wide, data });
        }
        let shape = head.get("cfg")?;
        let formula = head.get("formula")?;
        let Json::Map(cost) = head.get("cost")? else { return None };
        let number = |name: &str| formula.get(name)?.number();
        Some(Siyaq {
            net: Net::new(tables, shape.get("heads")?.number()? as usize, shape.get("layers")?.number()? as usize)?,
            words: std::str::from_utf8(parts[1]).ok()?.split('\n').enumerate().map(|(at, word)| (word.to_string(), at + 1)).collect(),
            letters: head.get("chars")?.text()?.chars().enumerate().map(|(at, c)| (c, at as u8 + 2)).collect(),
            forms: read_forms(parts[2])?,
            old: Neighbours::new(parts[4])?,
            bias: number("bias")?,
            weights: formula.get("w")?.numbers(),
            cost: cost.iter().filter_map(|(swap, n)| Some((swap.clone(), n.number()?))).collect(),
            line: number("line")?,
            down: number("down")?,
            up: number("up")?,
            seen: Mutex::new(HashMap::new()),
        })
    }

    fn read(&self, found: &[text::Token]) -> BTreeMap<usize, Vec<(usize, [f32; 4])>> {
        let mut result = BTreeMap::new();
        for from in (0..found.len()).step_by(STEP) {
            let low = from.saturating_sub(BESIDE);
            let high = found.len().min(from + STEP + BESIDE);
            let (mut codes, mut ids, mut spots) = (Vec::new(), Vec::new(), Vec::new());
            for (at, token) in found.iter().enumerate().take(high).skip(low) {
                let folded = fold_all(&token.word);
                ids.push(self.words.get(&folded).copied().unwrap_or(0));
                let mut code = [0u8; 16];
                if token.word.chars().next().is_some_and(letter) {
                    for (slot, c) in code.iter_mut().zip(folded.chars()) {
                        *slot = self.letters.get(&c).copied().unwrap_or(1);
                    }
                    if (from..from + STEP).contains(&at) {
                        let last = token.word.chars().count() - 1;
                        for (place, c) in token.word.chars().take(16).enumerate() {
                            if let Some((kind, _)) = group(c).filter(|(kind, _)| matches!(kind, 0 | 3) || place == last) {
                                spots.push(Spot { word: at - low, letter: place, kind });
                            }
                        }
                    }
                }
                codes.push(code);
            }
            if spots.is_empty() || !spots.iter().any(|spot| self.forms.contains_key(&fold_all(&found[low + spot.word].word))) {
                continue;
            }
            let window = (codes, ids, spots);
            let known = self.seen.lock().ok().and_then(|seen| seen.get(&window).cloned());
            let chances = known.unwrap_or_else(|| self.net.run(&window.0, &window.1, &window.2));
            for (spot, chance) in window.2.iter().zip(&chances) {
                result.entry(low + spot.word).or_insert_with(Vec::new).push((spot.letter, *chance));
            }
            if let Ok(mut seen) = self.seen.lock() {
                if seen.len() >= KEPT {
                    seen.clear();
                }
                seen.insert(window, chances);
            }
        }
        result
    }

    pub fn check(&self, text: &str) -> Vec<Mark> {
        let text: Vec<char> = text.chars().collect();
        let found = for_net(&text);
        let beside = for_neighbours(&text);
        let words: Vec<String> = beside.iter().map(|token| token.word.clone()).collect();
        let mut marks = Vec::new();
        for (at, chances) in self.read(&found) {
            let (typed, start, end) = (&found[at].word, found[at].start, found[at].end);
            let folded = fold_all(typed);
            let Some(forms) = self.forms.get(&folded) else { continue };
            let Some(typed_level) = forms.iter().find(|(word, _)| word == typed).map(|x| x.1) else { continue };
            let value = |word: &str| -> f64 {
                let letters: Vec<char> = word.chars().collect();
                chances.iter().map(|(place, chance)| group(letters[*place]).map_or(-1e9, |(_, at)| chance[at] as f64)).sum()
            };
            let mut top: Option<(f64, &str, u8)> = None;
            for (word, level) in forms.iter().filter(|(word, level)| word != typed && *level >= 31) {
                let now = value(word);
                if top.is_none_or(|(best, name, _)| now > best || now == best && word.as_str() > name) {
                    top = Some((now, word, *level));
                }
            }
            let Some((best, offered, level)) = top else { continue };
            let gain = best - value(typed);
            let mut choice = Choice { start, end, typed, offered, value: gain };
            let good = if rules::family(typed).is_some() && rules::family(offered).is_some() {
                rules::that(&text, &choice, self.down, self.up)
            } else if gain <= -1.0 || rules::variant(&folded) || typed == "لدي" || typed == "لدى" {
                false
            } else {
                let place = beside.iter().position(|token| token.start == start && token.end > start);
                let times = |level: u8| if level == 0 { 0.0 } else { 2f64.powf((level as f64 - 1.0) / 10.0) };
                choice.value = self.weigh(typed, offered, gain, times(typed_level), times(level), &words, place);
                rules::allow(&text, &choice, times(typed_level), times(level), self.line)
            };
            let offered = if good { rules::after_said(&text[..start], typed, offered) } else { None };
            if let Some(offered) = offered {
                marks.push(Mark { start, end, typed: typed.clone(), offered, value: choice.value });
            }
        }
        marks
    }

    #[allow(clippy::too_many_arguments)]
    fn weigh(&self, typed: &str, offered: &str, gain: f64, typed_times: f64, offered_times: f64, words: &[String], place: Option<usize>) -> f64 {
        let yes = |value: bool| if value { 1.0 } else { 0.0 };
        let paired = self.old.pairs.get(typed).is_some_and(|list| list.iter().any(|(word, _)| word == offered));
        let sure = place.filter(|_| paired).and_then(|at| self.old.best(words, at)).filter(|(word, _)| word == offered).map_or(0.0, |x| x.1);
        let changed = text::same_letters(typed, offered);
        let has = |swaps: &[&str]| yes(changed.iter().any(|x| swaps.contains(&x.as_str())));
        let price: f64 = typed.chars().zip(offered.chars()).filter(|(a, b)| a != b).map(|(a, b)| self.cost.get(&format!("{b}{a}")).copied().unwrap_or(5.0)).sum();
        let common = (typed_times + 1.0).ln() / 5.0;
        let mut clues = vec![gain / 3.0, gain.min(3.0) / 3.0, price / 5.0, sure, yes(sure > 0.0), yes(paired), (offered_times + 1.0).ln() / 5.0, common];
        clues.extend(["اأ", "اإ", "أا", "أإ", "إأ", "ةه", "هة", "يى", "ىي"].iter().map(|swap| has(&[swap])));
        clues.push(yes(typed.chars().count() < 4));
        clues.push(yes(typed.starts_with(['أ', 'ن']) && !typed.ends_with(['ة', 'ه'])));
        clues.push(yes(["علي", "إلي", "الي"].contains(&typed)));
        clues.extend([&["يى", "ىي"][..], &["هة"], &["ةه"], &["أا", "إا"]].iter().map(|set| has(set) * common));
        self.bias + clues.iter().zip(&self.weights).map(|(a, b)| a * b).sum::<f64>()
    }
}

#[no_mangle]
pub unsafe extern "C" fn siyaq_open(data: *const u8, size: usize) -> *mut Siyaq {
    let file = std::slice::from_raw_parts(data, size);
    let found = catch_unwind(|| Siyaq::new(file)).ok().flatten();
    found.map_or(std::ptr::null_mut(), |found| Box::into_raw(Box::new(found)))
}

#[no_mangle]
pub unsafe extern "C" fn siyaq_check(siyaq: *const Siyaq, text: *const u8, size: usize, answer: *mut *mut u8) -> usize {
    let Ok(text) = std::str::from_utf8(std::slice::from_raw_parts(text, size)) else { return 0 };
    let siyaq = &*siyaq;
    let Ok(marks) = catch_unwind(AssertUnwindSafe(|| siyaq.check(text))) else { return 0 };
    let lines: Vec<String> = marks.iter().map(|m| format!("{}\t{}\t{}\t{}\t{:.3}", m.start, m.end, m.typed, m.offered, m.value)).collect();
    let bytes = lines.join("\n").into_bytes().into_boxed_slice();
    let size = bytes.len();
    *answer = Box::into_raw(bytes) as *mut u8;
    size
}

#[no_mangle]
pub unsafe extern "C" fn siyaq_free(answer: *mut u8, size: usize) {
    if !answer.is_null() {
        drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(answer, size)));
    }
}

#[no_mangle]
pub unsafe extern "C" fn siyaq_close(siyaq: *mut Siyaq) {
    if !siyaq.is_null() {
        drop(Box::from_raw(siyaq));
    }
}
