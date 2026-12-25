pub fn mark(c: char) -> bool {
    matches!(c, '\u{610}'..='\u{61a}' | '\u{640}' | '\u{64b}'..='\u{65f}' | '\u{670}' | '\u{6d6}'..='\u{6ed}' | '\u{200b}'..='\u{200f}' | '\u{61c}')
}

pub fn arabic(c: char) -> bool {
    matches!(c, '\u{620}'..='\u{65f}' | '\u{66e}'..='\u{6d3}' | '\u{6d5}'..='\u{6ef}' | '\u{6fa}'..='\u{6ff}' | '\u{200c}'..='\u{200f}' | '\u{61c}')
}

fn digit(c: char) -> bool {
    matches!(c, '0'..='9' | '\u{660}'..='\u{669}' | '\u{6f0}'..='\u{6f9}')
}

pub const SIGNS: &str = ".،؛:؟!?\n()«»\"|*=";

pub fn letter(c: char) -> bool {
    c.is_alphabetic() && !mark(c)
}

pub fn bare(word: &[char]) -> String {
    word.iter()
        .filter(|&&c| !mark(c))
        .map(|&c| match c {
            'ٱ' => 'ا',
            'ی' => 'ي',
            'ک' => 'ك',
            other => other,
        })
        .collect()
}

pub fn fold(word: &str) -> String {
    let letters: Vec<char> = word.chars().collect();
    let last = letters.len().wrapping_sub(1);
    letters
        .iter()
        .enumerate()
        .map(|(at, c)| match c {
            'أ' | 'إ' | 'آ' => 'ا',
            'ى' if at == last && at > 0 => 'ي',
            'ة' if at == last && at > 0 => 'ه',
            other => *other,
        })
        .collect()
}

pub fn fold_all(word: &str) -> String {
    word.chars()
        .map(|c| match c {
            'أ' | 'إ' | 'آ' => 'ا',
            'ى' => 'ي',
            'ة' => 'ه',
            'ظ' => 'ض',
            other => other,
        })
        .collect()
}

pub fn group(c: char) -> Option<(usize, usize)> {
    ["اأإآ", "يى", "هة", "ضظ"].iter().enumerate().find_map(|(kind, set)| set.chars().position(|x| x == c).map(|at| (kind, at)))
}

pub fn same_letters(typed: &str, offered: &str) -> Vec<String> {
    typed.chars().zip(offered.chars()).filter(|(a, b)| a != b).map(|(a, b)| format!("{a}{b}")).collect()
}

pub struct Token {
    pub word: String,
    pub start: usize,
    pub end: usize,
    pub solid: bool,
}

pub fn pieces(text: &[char]) -> Vec<Token> {
    let mut found = Vec::new();
    let mut at = 0;
    while at < text.len() {
        let first = text[at];
        let same: fn(char) -> bool = if arabic(first) {
            arabic
        } else if digit(first) {
            digit
        } else if first.is_ascii_alphabetic() {
            |c| c.is_ascii_alphabetic()
        } else {
            if SIGNS.contains(first) {
                found.push(Token { word: first.to_string(), start: at, end: at + 1, solid: false });
            }
            at += 1;
            continue;
        };
        let end = text[at..].iter().position(|&c| !same(c)).map_or(text.len(), |n| at + n);
        let word = if arabic(first) {
            bare(&text[at..end])
        } else if digit(first) {
            "<n>".into()
        } else {
            "<l>".into()
        };
        if !word.is_empty() {
            found.push(Token { word, start: at, end, solid: letter(first) });
        }
        at = end;
    }
    found
}

fn stop(at: usize) -> Token {
    Token { word: "<s>".into(), start: at, end: at, solid: false }
}

pub fn for_net(text: &[char]) -> Vec<Token> {
    let mut found = vec![stop(0)];
    for mut token in pieces(text) {
        if token.word == "\n" {
            token.word = "<s>".into();
        }
        if token.solid || found[found.len() - 1].word != token.word {
            found.push(token);
        }
    }
    found.push(stop(text.len()));
    found
}

pub fn for_neighbours(text: &[char]) -> Vec<Token> {
    let mut found = vec![stop(0)];
    for mut token in pieces(text) {
        if token.word.chars().count() == 1 && SIGNS.contains(&token.word) {
            token.word = "<s>".into();
        }
        if token.word != "<s>" || found[found.len() - 1].word != "<s>" {
            found.push(token);
        }
    }
    found.push(stop(text.len()));
    found.push(stop(text.len()));
    found
}
