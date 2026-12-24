from app.extraction.normalizer import control, protocol, sku, skus, specification


def test_variants_and_references() -> None:
    assert sku(" 1234 ‑ 1234-ind ") == "1234-1234-IND"
    assert skus("1234-1234 1234-1234IND 1234-1234-IND 1234-1234") == [
        "1234-1234",
        "1234-1234IND",
        "1234-1234-IND",
    ]
    assert not skus("S4098-0025 7272-0026:218")


def test_normalized_names_and_quantities() -> None:
    assert protocol(" map net 2 ") == "MAPNET II"
    assert protocol("ID Net") == "IDNet"
    assert control("2120 TrueAlarm CDTs") == "2120 CDT"
    spec = specification("Test", "−9° C, 1/2 A and 150 µA")
    assert spec.original_value.endswith("µA")
    assert spec.units == ["°C", "A", "μA"]
    assert spec.numbers == [-9, 0.5, 150]
