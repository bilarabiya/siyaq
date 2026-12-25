use std::io::{BufRead, Write};

fn main() {
    let path = std::env::args().nth(1).expect("the data file");
    let siyaq = siyaq::Siyaq::new(&std::fs::read(path).expect("read the data file")).expect("a siyaq data file");
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines().map_while(Result::ok) {
        let marks: Vec<String> = siyaq.check(&line).iter().map(|m| format!("{}\t{}\t{}\t{}\t{:.3}", m.start, m.end, m.typed, m.offered, m.value)).collect();
        writeln!(out, "{}", marks.join("\u{1f}")).unwrap();
    }
}
