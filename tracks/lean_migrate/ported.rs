pub fn compute_overage(usage: u32) -> u32 {
    usage.saturating_sub(100)
}

fn main() {
    for arg in std::env::args().skip(1) {
        match arg.parse::<u32>() {
            Ok(usage) => println!("{}", compute_overage(usage)),
            Err(_) => {
                eprintln!("usage must be an unsigned 32-bit integer");
                std::process::exit(2);
            }
        }
    }
}
