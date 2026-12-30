use rust_decimal::Decimal;
use serde::{de::Error as _, Deserialize, Deserializer, Serialize, Serializer};
use serde_json::value::RawValue;
use std::{fmt, ops::Deref, str::FromStr};

/// A decimal read from its text, digit for digit: `1.50` stays `1.50`. A number that does
/// not fit (over 28 digits) is an error, never rounded. JSON numbers are read from the
/// message text too, so they never pass through a float.
///
/// So it reads from JSON text (`serde_json::from_str`, `from_slice`) only, not from a reader or
/// a `serde_json::Value`.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Default)]
pub struct Num(pub Decimal);

const MAX_SCALE: i64 = 28;

impl Num {
    pub const ZERO: Num = Num(Decimal::ZERO);

    /// `10^-places`: the step of a number with that many decimal places.
    pub fn step(places: i64) -> Option<Num> {
        u32::try_from(places)
            .ok()
            .and_then(|p| Decimal::try_from_i128_with_scale(1, p).ok())
            .map(Num)
    }
}

impl FromStr for Num {
    type Err = String;

    fn from_str(s: &str) -> Result<Num, String> {
        let bad = || format!("not a number: {s:?}");
        let too_long = || format!("{s:?} has more digits than can be kept exactly");
        let b = s.as_bytes();
        let (negative, mut i) = match b.first() {
            Some(b'-') => (true, 1),
            Some(b'+') => (false, 1),
            _ => (false, 0),
        };
        let (mut mantissa, mut scale, mut digits, mut dot) = (0i128, 0i64, 0usize, false);
        while i < b.len() {
            match b[i] {
                c @ b'0'..=b'9' => {
                    mantissa = mantissa
                        .checked_mul(10)
                        .and_then(|m| m.checked_add(i128::from(c - b'0')))
                        .ok_or_else(too_long)?;
                    digits += 1;
                    scale += i64::from(dot);
                }
                b'.' if !dot => dot = true,
                b'e' | b'E' if digits > 0 => {
                    let exp: i64 = s[i + 1..].parse().map_err(|_| bad())?;
                    scale = scale.checked_sub(exp).ok_or_else(too_long)?;
                    break;
                }
                _ => return Err(bad()),
            }
            i += 1;
        }
        if digits == 0 {
            return Err(bad());
        }
        if mantissa == 0 {
            scale = scale.clamp(0, MAX_SCALE);
        }
        while scale < 0 {
            mantissa = mantissa.checked_mul(10).ok_or_else(too_long)?;
            scale += 1;
        }
        let fits = |m: i128, sc: i64| {
            u32::try_from(sc).ok().and_then(|sc| Decimal::try_from_i128_with_scale(m, sc).ok())
        };
        let mut out = fits(mantissa, scale);
        // Dropping zeros from the end of a fraction loses nothing.
        while out.is_none() && scale > 0 && mantissa % 10 == 0 {
            mantissa /= 10;
            scale -= 1;
            out = fits(mantissa, scale);
        }
        let mut out = out.ok_or_else(too_long)?;
        if negative && !out.is_zero() {
            out.set_sign_negative(true);
        }
        Ok(Num(out))
    }
}

impl<'de> Deserialize<'de> for Num {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Num, D::Error> {
        let raw = <&RawValue>::deserialize(d)?.get();
        let text = raw.strip_prefix('"').and_then(|r| r.strip_suffix('"')).unwrap_or(raw);
        text.parse().map_err(D::Error::custom)
    }
}

impl Serialize for Num {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_str(&self.0)
    }
}

impl fmt::Display for Num {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.0.fmt(f)
    }
}

impl fmt::Debug for Num {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(&self.0, f)
    }
}

impl Deref for Num {
    type Target = Decimal;
    fn deref(&self) -> &Decimal {
        &self.0
    }
}

impl From<Decimal> for Num {
    fn from(d: Decimal) -> Num {
        Num(d)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn same(s: &str) {
        assert_eq!(s.parse::<Num>().unwrap().to_string(), s);
        assert_eq!(serde_json::from_str::<Num>(s).unwrap().to_string(), s);
        assert_eq!(serde_json::from_str::<Num>(&format!("\"{s}\"")).unwrap().to_string(), s);
    }

    #[test]
    fn keeps_every_digit() {
        for s in [
            "0",
            "0.10",
            "78381.6",
            "-1.500",
            "0.000000000012345678",
            "12345678901234567.890123456",
            "9007199254740993",
            "0.1234567890123456789012345678",
            "79228162514264337593543950335",
        ] {
            same(s);
        }
    }

    #[test]
    fn reads_exponents_exactly() {
        for (s, want) in [
            ("1e-7", "0.0000001"),
            ("2E+2", "200"),
            ("1.50E1", "15.0"),
            ("0E-40", "0.0000000000000000000000000000"),
        ] {
            assert_eq!(s.parse::<Num>().unwrap().to_string(), want);
        }
    }

    #[test]
    fn refuses_what_does_not_fit() {
        for s in [
            "0.12345678901234567890123456789",
            "79228162514264337593543950336",
            "1e-29",
            "1e29",
            "1e999999999999",
            "123456789012345678901234567890123456789012345",
        ] {
            assert!(s.parse::<Num>().unwrap_err().contains("more digits"), "{s}");
        }
        // Extra zeros carry no digits, so they are dropped rather than refused.
        assert_eq!(
            "1.0000000000000000000000000000000".parse::<Num>().unwrap(),
            "1".parse().unwrap()
        );
    }

    #[test]
    fn refuses_text() {
        for s in [
            "", "-", ".", "NaN", "Infinity", "1,5", "1.2.3", " 1", "1 ", "0x1", "1e", "e5", "--1",
            "null",
        ] {
            assert!(s.parse::<Num>().is_err(), "{s:?}");
        }
        assert!(serde_json::from_str::<Num>("null").is_err());
        assert!(serde_json::from_str::<Num>("true").is_err());
    }
}
