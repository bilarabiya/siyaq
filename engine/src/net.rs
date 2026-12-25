use std::collections::HashMap;

pub struct Table {
    pub wide: usize,
    pub data: Vec<f32>,
}

impl Table {
    fn row(&self, at: usize) -> &[f32] {
        &self.data[at * self.wide..(at + 1) * self.wide]
    }
}

struct Linear {
    weight: Table,
    bias: Vec<f32>,
}

fn dot(a: &[f32], b: &[f32]) -> f32 {
    let mut sums = [0f32; 16];
    let (left, right) = (a.chunks_exact(16), b.chunks_exact(16));
    let rest: f32 = left.remainder().iter().zip(right.remainder()).map(|(x, y)| x * y).sum();
    for (x, y) in left.zip(right) {
        for i in 0..16 {
            sums[i] += x[i] * y[i];
        }
    }
    sums.iter().sum::<f32>() + rest
}

impl Linear {
    fn run(&self, input: &[f32]) -> Vec<f32> {
        self.bias.iter().enumerate().map(|(row, bias)| dot(self.weight.row(row), input) + bias).collect()
    }
}

struct Norm {
    scale: Vec<f32>,
    shift: Vec<f32>,
}

impl Norm {
    fn run(&self, input: &[f32]) -> Vec<f32> {
        let size = input.len() as f32;
        let mean = input.iter().sum::<f32>() / size;
        let spread = (input.iter().map(|x| (x - mean) * (x - mean)).sum::<f32>() / size + 1e-5).sqrt();
        input.iter().zip(self.scale.iter().zip(&self.shift)).map(|(x, (a, b))| (x - mean) / spread * a + b).collect()
    }
}

struct Block {
    before: Norm,
    middle: Norm,
    ask: Linear,
    out: Linear,
    up: Linear,
    down: Linear,
}

pub struct Net {
    heads: usize,
    letters: Table,
    places: Table,
    first: Linear,
    second: Linear,
    words: Table,
    enter: Linear,
    blocks: Vec<Block>,
    last: Norm,
    mix: Linear,
    end: Linear,
    kinds: Table,
}

#[derive(PartialEq, Eq, Hash)]
pub struct Spot {
    pub word: usize,
    pub letter: usize,
    pub kind: usize,
}

fn erf(x: f32) -> f32 {
    let x = x as f64;
    let t = 1.0 / (1.0 + 0.5 * x.abs());
    let powers = [-1.26551223, 1.00002368, 0.37409196, 0.09678418, -0.18628806, 0.27886807, -1.13520398, 1.48851587, -0.82215223, 0.17087277];
    let sum = powers.iter().rev().fold(0.0, |sum, power| sum * t + power);
    let rest = t * (-x * x + sum).exp();
    (if x >= 0.0 { 1.0 - rest } else { rest - 1.0 }) as f32
}

fn gelu(x: f32) -> f32 {
    if x > 6.0 {
        x
    } else if x < -6.0 {
        0.0
    } else {
        0.5 * x * (1.0 + erf(x * std::f32::consts::FRAC_1_SQRT_2))
    }
}

impl Net {
    pub fn new(mut parts: HashMap<String, Table>, heads: usize, layers: usize) -> Option<Net> {
        let mut table = |name: &str| parts.remove(name);
        let mut linear = |name: &str| -> Option<Linear> {
            Some(Linear { weight: table(&format!("{name}.weight"))?, bias: table(&format!("{name}.bias"))?.data })
        };
        let (first, second, enter, mix, end) = (linear("c1")?, linear("c2")?, linear("p")?, linear("x")?, linear("y")?);
        let mut blocks = Vec::new();
        for layer in 0..layers {
            let mut norm = |name: &str| linear(&format!("bl.{layer}.{name}")).map(|l| Norm { scale: l.weight.data, shift: l.bias });
            let (before, middle) = (norm("a")?, norm("b")?);
            let mut part = |name: &str| linear(&format!("bl.{layer}.{name}"));
            blocks.push(Block { before, middle, ask: part("q")?, out: part("o")?, up: part("u")?, down: part("v")? });
        }
        let last = linear("n").map(|l| Norm { scale: l.weight.data, shift: l.bias })?;
        Some(Net { heads, letters: table("ch.weight")?, places: table("pos")?, first, second, words: table("w.weight")?, enter, blocks, last, mix, end, kinds: table("g.weight")? })
    }

    fn conv(layer: &Linear, input: &[Vec<f32>], used: usize) -> Vec<Vec<f32>> {
        let wide = input[0].len();
        let mut result = Vec::with_capacity(used);
        let mut near = vec![0f32; wide * 3];
        for place in 0..used {
            for step in 0..3 {
                for channel in 0..wide {
                    let at = place + step;
                    near[channel * 3 + step] = if at == 0 || at > input.len() { 0.0 } else { input[at - 1][channel] };
                }
            }
            result.push(layer.run(&near));
        }
        result
    }

    fn word(&self, codes: &[u8; 16]) -> Vec<Vec<f32>> {
        let used = codes.iter().take_while(|&&code| code > 0).count();
        let size = self.first.bias.len();
        if used == 0 {
            return Vec::new();
        }
        let input: Vec<Vec<f32>> = (0..16).map(|at| self.letters.row(codes[at] as usize).iter().zip(self.places.row(at)).map(|(a, b)| a + b).collect()).collect();
        let mut one = Self::conv(&self.first, &input, used);
        one.iter_mut().flatten().for_each(|x| *x = gelu(*x));
        let mut padded = one.clone();
        if used < 16 {
            padded.push(vec![0.0; size]);
        }
        let two = Self::conv(&self.second, &padded, used);
        for (a, b) in one.iter_mut().flatten().zip(two.iter().flatten()) {
            *a += gelu(*b);
        }
        one
    }

    pub fn run(&self, codes: &[[u8; 16]], ids: &[usize], spots: &[Spot]) -> Vec<[f32; 4]> {
        let count = codes.len();
        let shapes: Vec<_> = codes.iter().map(|code| self.word(code)).collect();
        let mut flow: Vec<Vec<f32>> = (0..count)
            .map(|at| {
                let mut input = vec![-1e4f32; self.first.bias.len()];
                for row in &shapes[at] {
                    for (top, value) in input.iter_mut().zip(row) {
                        *top = top.max(*value);
                    }
                }
                input.extend(self.words.row(ids[at]));
                self.enter.run(&input)
            })
            .collect();
        let size = self.last.scale.len();
        let head = size / self.heads;
        let half = head / 2;
        let turns: Vec<Vec<(f32, f32)>> = (0..count)
            .map(|at| (0..half).map(|i| (at as f32 / 10000f32.powf(i as f32 / half as f32)).sin_cos()).map(|(sin, cos)| (cos, sin)).collect())
            .collect();
        let turn = |part: &mut [f32], at: usize| {
            for i in 0..half {
                let ((cos, sin), a, b) = (turns[at][i], part[i], part[half + i]);
                part[i] = a * cos - b * sin;
                part[half + i] = a * sin + b * cos;
            }
        };
        for block in &self.blocks {
            let mut asked: Vec<Vec<f32>> = flow.iter().map(|x| block.ask.run(&block.before.run(x))).collect();
            for (at, row) in asked.iter_mut().enumerate() {
                for part in row[..2 * size].chunks_mut(head) {
                    turn(part, at);
                }
            }
            for at in 0..count {
                let mut mixed = vec![0f32; size];
                for h in 0..self.heads {
                    let from = h * head;
                    let query = &asked[at][from..from + head];
                    let scale = 1.0 / (head as f32).sqrt();
                    let mut share: Vec<f32> = asked.iter().map(|row| dot(query, &row[size + from..size + from + head]) * scale).collect();
                    let top = share.iter().cloned().fold(f32::MIN, f32::max);
                    share.iter_mut().for_each(|x| *x = (*x - top).exp());
                    let sum: f32 = share.iter().sum();
                    for (row, part) in asked.iter().zip(&share) {
                        let part = part / sum;
                        for (m, v) in mixed[from..from + head].iter_mut().zip(&row[2 * size + from..2 * size + from + head]) {
                            *m += part * v;
                        }
                    }
                }
                for (x, y) in flow[at].iter_mut().zip(block.out.run(&mixed)) {
                    *x += y;
                }
            }
            for x in flow.iter_mut() {
                let mut wide = block.up.run(&block.middle.run(x));
                wide.iter_mut().for_each(|y| *y = gelu(*y));
                for (a, b) in x.iter_mut().zip(block.down.run(&wide)) {
                    *a += b;
                }
            }
        }
        spots
            .iter()
            .map(|spot| {
                let mut input = self.last.run(&flow[spot.word]);
                input.extend(&shapes[spot.word][spot.letter]);
                let mixed: Vec<f32> = self.mix.run(&input).iter().zip(self.kinds.row(spot.kind)).map(|(x, y)| gelu(x + y)).collect();
                let out = self.end.run(&mixed);
                let limit = if spot.kind == 0 { 4 } else { 2 };
                let top = out[..limit].iter().cloned().fold(f32::MIN, f32::max);
                let sum = out[..limit].iter().map(|x| (x - top).exp()).sum::<f32>().ln() + top;
                let mut result = [-1e9f32; 4];
                (0..limit).for_each(|i| result[i] = out[i] - sum);
                result
            })
            .collect()
    }
}
