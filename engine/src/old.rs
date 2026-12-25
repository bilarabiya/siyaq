use crate::json::Json;
use crate::text::{fold, same_letters};
use std::collections::HashMap;

pub const STOP: &str = "<s>";
const PLACES: [&[isize]; 5] = [&[-1], &[1], &[-1, 1], &[-2, -1], &[1, 2]];
const SMOOTH: [f64; 5] = [4.0, 4.0, 2.0, 2.0, 2.0];
const SHARE: [f64; 5] = [1.0, 1.0, 0.6, 0.4, 0.4];
const SWAPS: [&str; 11] = ["اأ", "اإ", "اآ", "هة", "ةه", "يى", "ىي", "إا", "أا", "أإ", "إأ"];

pub struct Neighbours {
    keys: Vec<u32>,
    levels: Vec<u8>,
    times: HashMap<String, f64>,
    pub pairs: HashMap<String, Vec<(String, f64)>>,
    middle: Vec<f64>,
    spread: Vec<f64>,
    weights: Vec<f64>,
    crc: [u32; 256],
}

impl Neighbours {
    pub fn new(data: &[u8]) -> Option<Neighbours> {
        let size = u32::from_le_bytes(data.get(..4)?.try_into().ok()?) as usize;
        let head = Json::read(std::str::from_utf8(data.get(4..4 + size)?).ok()?)?;
        let end = data.len().checked_sub(head.get("entries")?.number()? as usize)?;
        let (mut keys, mut sum, mut value, mut shift) = (Vec::with_capacity(data.len() - end), 0u32, 0u32, 0);
        for &byte in data.get(4 + size..end)? {
            value |= ((byte & 127) as u32).checked_shl(shift)?;
            shift += 7;
            if byte < 128 {
                sum = sum.wrapping_add(value);
                keys.push(sum);
                (value, shift) = (0, 0);
            }
        }
        let Json::Map(times) = head.get("times")? else { return None };
        let Json::Map(pairs) = head.get("pairs")? else { return None };
        let weights = head.get("weights")?.list();
        let mut crc = [0u32; 256];
        for (at, slot) in crc.iter_mut().enumerate() {
            *slot = (0..8).fold(at as u32, |c, _| if c & 1 == 1 { 0xEDB88320 ^ (c >> 1) } else { c >> 1 });
        }
        if keys.len() != data.len() - end || weights.len() != 3 {
            return None;
        }
        Some(Neighbours {
            keys,
            levels: data[end..].to_vec(),
            times: times.iter().filter_map(|(word, n)| Some((word.clone(), n.number()?))).collect(),
            pairs: pairs
                .iter()
                .map(|(word, list)| (word.clone(), list.list().iter().filter_map(|pair| Some((pair.list().first()?.text()?.to_string(), pair.list().get(1)?.number()?))).collect()))
                .collect(),
            middle: weights[0].numbers(),
            spread: weights[1].numbers(),
            weights: weights[2].numbers(),
            crc,
        })
    }

    fn count(&self, table: usize, word: &str, around: &[&str]) -> f64 {
        let name = format!("{table} {word} {}", around.join(" "));
        let wanted = !name.bytes().fold(!0u32, |c, byte| self.crc[((c ^ byte as u32) & 255) as usize] ^ (c >> 8));
        self.keys.binary_search(&wanted).map_or(0.0, |at| 2f64.powf(self.levels[at] as f64 / 12.0))
    }

    pub fn best(&self, words: &[String], at: usize) -> Option<(String, f64)> {
        let typed = &words[at];
        let mut top: Option<(String, f64)> = None;
        let near: Vec<String> = [-2, -1, 1, 2].iter().map(|step| at.checked_add_signed(*step).and_then(|i| words.get(i)).map_or(STOP.to_string(), |w| fold(w))).collect();
        let look = |step: isize| near[if step < 0 { step + 2 } else { step + 1 } as usize].as_str();
        for (offered, cost) in self.pairs.get(typed)? {
            let counts: Vec<(f64, f64)> = PLACES
                .iter()
                .enumerate()
                .map(|(table, places)| {
                    let around: Vec<&str> = places.iter().map(|&step| look(step)).collect();
                    (self.count(table, typed, &around), self.count(table, offered, &around))
                })
                .collect();
            if let Some(found) = self.clues(typed, offered, *cost, &counts, look(-1), look(1)) {
                let total: f64 = self.weights[self.weights.len() - 1] + found.iter().enumerate().map(|(i, value)| self.weights[i] * (value - self.middle[i]) / self.spread[i]).sum::<f64>();
                let sure = 1.0 / (1.0 + (-total).exp());
                if top.as_ref().is_none_or(|(_, best)| sure > *best) {
                    top = Some((offered.clone(), sure));
                }
            }
        }
        top
    }

    fn clues(&self, typed: &str, offered: &str, cost: f64, counts: &[(f64, f64)], left: &str, right: &str) -> Option<Vec<f64>> {
        let (nt, no) = (*self.times.get(typed)?, *self.times.get(offered)?);
        let mut odds = ((no + 0.5) / (nt + 0.5)).ln();
        let mut sides = Vec::new();
        for (i, &(ct, co)) in counts.iter().enumerate() {
            let mut gain = 0.0;
            if ct + co > 0.0 {
                let usual = (ct + co + 1.0) / (nt + no + 2.0);
                gain = ((co + SMOOTH[i] * usual) / (no + 0.5 + SMOOTH[i])).ln() - ((ct + SMOOTH[i] * usual) / (nt + 0.5 + SMOOTH[i])).ln();
                odds += SHARE[i] * gain;
            }
            sides.push(gain);
        }
        odds -= cost;
        let against = (0..2).any(|side| counts[side].0 + counts[side].1 >= 3.0 && sides[side] < -1.0);
        let support = (0..2).any(|side| counts[side].1 >= 2.0 && sides[side] > 0.0);
        if odds <= -1.0 || against || !support {
            return None;
        }
        let plain: Vec<f64> = counts[..2].iter().map(|(ct, co)| ((co + 0.5) / (no + 1.0)).ln() - ((ct + 0.5) / (nt + 1.0)).ln()).collect();
        let changed = same_letters(typed, offered);
        let yes = |value: bool| if value { 1.0 } else { 0.0 };
        let mut found = vec![odds / 5.0, no.ln() / 5.0, (nt + 1.0).ln() / 5.0];
        found.extend(counts.iter().flat_map(|(ct, co)| [ct.ln_1p() / 3.0, co.ln_1p() / 3.0]));
        found.push(plain[0].max(plain[1]) / 5.0);
        found.push(plain[0].min(plain[1]) / 5.0);
        found.push(counts[2..].iter().filter(|(_, co)| *co > 0.0).count() as f64 / 3.0);
        found.push(counts[2..].iter().filter(|(ct, _)| *ct > 0.0).count() as f64 / 3.0);
        found.extend(SWAPS.iter().map(|swap| yes(changed.iter().any(|x| x == swap))));
        found.push(yes(typed.chars().count() <= 3));
        found.push(yes(typed.ends_with("علي") || typed.ends_with("على")));
        found.push(yes(left.starts_with('<')));
        found.push(yes(right.starts_with('<')));
        Some(found)
    }
}
