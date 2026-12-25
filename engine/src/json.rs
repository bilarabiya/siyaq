use std::collections::HashMap;

#[derive(Debug, Clone)]
pub enum Json {
    Null,
    Number(f64),
    Text(String),
    List(Vec<Json>),
    Map(HashMap<String, Json>),
}

impl Json {
    pub fn read(text: &str) -> Option<Json> {
        let mut at = Reader { bytes: text.as_bytes(), place: 0 };
        at.value()
    }
    pub fn get(&self, name: &str) -> Option<&Json> {
        if let Json::Map(map) = self { map.get(name) } else { None }
    }
    pub fn number(&self) -> Option<f64> {
        if let Json::Number(number) = self { Some(*number) } else { None }
    }
    pub fn text(&self) -> Option<&str> {
        if let Json::Text(text) = self { Some(text) } else { None }
    }
    pub fn list(&self) -> &[Json] {
        if let Json::List(list) = self { list } else { &[] }
    }
    pub fn numbers(&self) -> Vec<f64> {
        self.list().iter().filter_map(Json::number).collect()
    }
}

struct Reader<'a> {
    bytes: &'a [u8],
    place: usize,
}

impl Reader<'_> {
    fn next(&mut self) -> Option<u8> {
        while self.bytes.get(self.place)?.is_ascii_whitespace() {
            self.place += 1;
        }
        self.bytes.get(self.place).copied()
    }
    fn take(&mut self, wanted: u8) -> Option<()> {
        (self.next()? == wanted).then(|| self.place += 1)
    }
    fn value(&mut self) -> Option<Json> {
        match self.next()? {
            b'{' => {
                self.place += 1;
                let mut map = HashMap::new();
                while self.next()? != b'}' {
                    let name = self.string()?;
                    self.take(b':')?;
                    map.insert(name, self.value()?);
                    if self.next()? == b',' {
                        self.place += 1;
                    }
                }
                self.place += 1;
                Some(Json::Map(map))
            }
            b'[' => {
                self.place += 1;
                let mut list = Vec::new();
                while self.next()? != b']' {
                    list.push(self.value()?);
                    if self.next()? == b',' {
                        self.place += 1;
                    }
                }
                self.place += 1;
                Some(Json::List(list))
            }
            b'"' => self.string().map(Json::Text),
            _ => {
                let start = self.place;
                while self.bytes.get(self.place).is_some_and(|b| !b",]} \n".contains(b)) {
                    self.place += 1;
                }
                let word = std::str::from_utf8(&self.bytes[start..self.place]).ok()?;
                match word {
                    "null" | "true" | "false" => Some(Json::Null),
                    _ => word.parse().ok().map(Json::Number),
                }
            }
        }
    }
    fn string(&mut self) -> Option<String> {
        self.take(b'"')?;
        let mut out = Vec::new();
        loop {
            let byte = *self.bytes.get(self.place)?;
            self.place += 1;
            match byte {
                b'"' => return String::from_utf8(out).ok(),
                b'\\' => {
                    let code = *self.bytes.get(self.place)?;
                    self.place += 1;
                    match code {
                        b'n' => out.push(b'\n'),
                        b't' => out.push(b'\t'),
                        b'u' => {
                            let hex = std::str::from_utf8(self.bytes.get(self.place..self.place + 4)?).ok()?;
                            self.place += 4;
                            let letter = char::from_u32(u32::from_str_radix(hex, 16).ok()?)?;
                            out.extend(letter.to_string().bytes());
                        }
                        other => out.push(other),
                    }
                }
                other => out.push(other),
            }
        }
    }
}
