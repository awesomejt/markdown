use std::collections::BTreeMap;

#[test]
fn non_ascii_boolean_map_key_errors_remain_valid_utf8() {
    // RUSTSEC-2026-0659: upstream's old key-error path could construct an
    // invalid UTF-8 String. Our production maps use String keys; still verify
    // the dependency fix rather than retaining a vulnerable exact pin.
    for key in ["éx", "💚", "日"] {
        let input = format!("{{\"{key}\":1}}");
        let error = serde_json::from_str::<BTreeMap<bool, u8>>(&input)
            .expect_err("a non-boolean map key must be rejected")
            .to_string();
        assert!(std::str::from_utf8(error.as_bytes()).is_ok());
    }
}

#[test]
fn private_raw_value_keys_remain_literal_and_json_depth_stays_bounded() {
    // raw_value is not enabled in any supported workspace feature set.
    // RUSTSEC-2026-0649/0650 must not turn an untrusted private-looking key
    // into a back door around the ordinary Value parser's nesting bound.
    let nested = format!("{}1{}", "[".repeat(140), "]".repeat(140));
    let input = serde_json::to_string(&BTreeMap::from([(
        "$serde_json::private::RawValue",
        nested.clone(),
    )]))
    .unwrap();
    let value: serde_json::Value = serde_json::from_str(&input).unwrap();
    assert_eq!(value["$serde_json::private::RawValue"], nested);
    assert!(serde_json::from_str::<serde_json::Value>(&nested).is_err());
}
