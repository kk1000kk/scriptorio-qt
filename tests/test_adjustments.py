from scriptoria_qt.adjustments import Adjustments, brightness_contrast_table, lookup_tables


def test_identity():
    assert Adjustments().is_identity()
    assert brightness_contrast_table(0, 0) == list(range(256))


def test_brightness_clamps():
    table = brightness_contrast_table(100, 0)
    assert table[0] == 100 and table[200] == 255
    assert brightness_contrast_table(-100, 0)[50] == 0


def test_contrast_limits():
    assert set(brightness_contrast_table(0, -255)) == {128}  # all mid-gray (round half to even)
    high = brightness_contrast_table(0, 255)  # factor 4 around the middle
    assert high[0] == 0 and high[255] == 255 and high[127] < high[128]


def test_color_balance_is_per_channel():
    red, green, blue = lookup_tables(Adjustments(red=10, green=-10))
    assert (red[100], green[100], blue[100]) == (110, 90, 100)
