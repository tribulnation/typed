use serde::{de::Error as _, Deserialize, Deserializer};
use serde_json::value::{to_raw_value, RawValue};

/// A type that reads some of the fields of `Full`, checked when compiling by [`view!`].
pub trait ViewOf<Full> {}

impl<T, V: ViewOf<T>> ViewOf<Vec<T>> for Vec<V> {}
impl<T, V: ViewOf<T>> ViewOf<Option<T>> for Option<V> {}

/// A view, and the venue's own text it was read from.
#[derive(Debug, Clone)]
pub struct Detailed<V> {
    pub view: V,
    pub raw: Box<RawValue>,
}

impl<T, V: ViewOf<T>> ViewOf<T> for Detailed<V> {}

impl<'de, V: serde::de::DeserializeOwned> Deserialize<'de> for Detailed<V> {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let raw = <&RawValue>::deserialize(d)?;
        let view = serde_json::from_str(raw.get()).map_err(D::Error::custom)?;
        Ok(Detailed { view, raw: to_raw_value(raw).map_err(D::Error::custom)? })
    }
}

/// Declares a struct reading some fields of a full response type. A field that does not
/// exist there, or has another type, does not compile. Fields after `;` are views too.
///
/// ```
/// #[derive(serde::Deserialize)]
/// pub struct Fee { coin: String, amount: String }
/// #[derive(serde::Deserialize)]
/// pub struct Order { id: String, price: String, fees: Vec<Fee> }
/// typed_core::view! { struct FeeCoin of Fee { coin: String } }
/// typed_core::view! { struct Brief of Order { id: String; fees: Vec<FeeCoin> } }
/// ```
///
/// ```compile_fail
/// #[derive(serde::Deserialize)]
/// pub struct Order { id: String, price: String }
/// typed_core::view! { struct Wrong of Order { size: String } }
/// ```
///
/// ```compile_fail
/// #[derive(serde::Deserialize)]
/// pub struct Order { id: String, price: String }
/// typed_core::view! { struct Wrong of Order { price: i64 } }
/// ```
#[macro_export]
macro_rules! view {
    ($(#[$m:meta])* $v:vis struct $name:ident of $full:ty {
        $($f:ident : $t:ty),* $(,)? $(; $($g:ident : $u:ty),* $(,)?)?
    }) => {
        $(#[$m])*
        #[allow(non_snake_case, dead_code)]
        #[derive(Debug, Clone, $crate::serde::Deserialize)]
        #[serde(crate = "typed_core::serde")]
        $v struct $name { $(pub $f: $t,)* $($(pub $g: $u,)*)? }
        impl $crate::ViewOf<$full> for $name {}
        const _: () = {
            #[allow(dead_code, unused_variables)]
            fn check(full: $full) {
                fn fits<F, V: $crate::ViewOf<F>>(_: F, _: ::std::marker::PhantomData<V>) {}
                $(let _: $t = full.$f;)*
                $($(fits(full.$g, ::std::marker::PhantomData::<$u>);)*)?
            }
        };
    };
}
