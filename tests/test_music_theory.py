"""AIRWAVE AI - Unit Tests: Music Theory & Quantization
"""

import pytest
from app.music.scales import (
    midi_to_freq,
    freq_to_midi,
    note_name_to_midi,
    midi_to_note_info,
    get_scale_notes,
    quantize_to_scale,
    get_keyboard_layout,
    get_keyboard_key_at_x,
    get_piano_hover_and_target,
)
from app.music.chords import (
    get_chord_notes,
    get_diatonic_chords,
    generate_progression,
)
from app.music.melody import (
    generate_melody_motif,
    score_practice_attempt,
)


def test_pitch_conversions():
    # A4 is MIDI 69 and 440 Hz
    assert midi_to_freq(69) == pytest.approx(440.0, 0.01)
    assert freq_to_midi(440.0) == 69
    # C4 is MIDI 60
    assert note_name_to_midi("C", octave=4) == 60
    assert midi_to_freq(60) == pytest.approx(261.63, 0.1)


def test_note_metadata():
    info_c = midi_to_note_info(60)
    assert info_c["name"] == "C4"
    assert info_c["is_black"] is False

    info_csharp = midi_to_note_info(61)
    assert info_csharp["name"] == "C#4"
    assert info_csharp["is_black"] is True


def test_scale_generation():
    notes = get_scale_notes(root="C", scale_type="major", start_octave=4, num_octaves=1)
    note_names = [n["pitch_class"] for n in notes]
    assert note_names == ["C", "D", "E", "F", "G", "A", "B"]

    pentatonic = get_scale_notes(root="A", scale_type="pentatonic_minor", start_octave=4, num_octaves=1)
    p_names = [n["pitch_class"] for n in pentatonic]
    assert p_names == ["A", "C", "D", "E", "G"]


def test_scale_quantization():
    # In C major (C, D, E, F, G, A, B), C# (61) should quantize to C (60) or D (62)
    q = quantize_to_scale(61.0, root="C", scale_type="major")
    assert q in (60, 62)
    # Exact note in scale should stay intact
    assert quantize_to_scale(60.0, root="C", scale_type="major") == 60


def test_note_name_parsing_handles_flats_and_invalid_values():
    assert note_name_to_midi("Db", octave=4) == 61
    assert note_name_to_midi("Bb", octave=4) == 70
    assert note_name_to_midi("F#", octave=4) == 66

    with pytest.raises(ValueError):
        note_name_to_midi("C##")
    with pytest.raises(ValueError):
        note_name_to_midi("")


def test_keyboard_layout():
    layout = get_keyboard_layout(start_midi=48, num_keys=25)
    assert len(layout) == 25
    assert (layout[0]["midi"], layout[-1]["midi"]) == (48, 72)
    white_keys = [k for k in layout if k["key_type"] == "white"]
    black_keys = [k for k in layout if k["key_type"] == "black"]
    assert len(white_keys) + len(black_keys) == 25
    assert len(white_keys) == 15
    assert len(black_keys) == 10

    assert get_keyboard_layout(num_keys=0) == []


def test_keyboard_key_selection_prioritizes_black_keys():
    layout = get_keyboard_layout(start_midi=48, num_keys=25)
    c_sharp = next(key for key in layout if key["midi"] == 49)
    c_sharp_center = (c_sharp["x_start"] + c_sharp["x_end"]) / 2

    assert get_keyboard_key_at_x(layout, c_sharp_center)["midi"] == 49
    assert get_keyboard_key_at_x(layout, 0.0)["midi"] == 48
    assert get_keyboard_key_at_x(layout, -0.01) is None


def test_keyboard_hit_test_uses_white_key_fallback():
    layout = get_keyboard_layout(start_midi=48, num_keys=25)
    d_key = next(key for key in layout if key["midi"] == 50)
    d_center = (d_key["x_start"] + d_key["x_end"]) / 2

    assert get_keyboard_key_at_x(layout, d_center)["midi"] == 50


def test_piano_hover_and_pressed_target_share_the_same_hit():
    layout = get_keyboard_layout(start_midi=48, num_keys=25)
    c_sharp = next(key for key in layout if key["midi"] == 49)
    x = (c_sharp["x_start"] + c_sharp["x_end"]) / 2

    hover, target = get_piano_hover_and_target(layout, x, True, False, True)
    hover_only, no_target = get_piano_hover_and_target(layout, x, True, False, False)

    assert hover["midi"] == target["midi"] == 49
    assert hover_only["midi"] == 49
    assert no_target is None
    assert get_piano_hover_and_target(layout, x, False, False, True) == (None, None)
    assert get_piano_hover_and_target(layout, x, True, True, True) == (None, None)


@pytest.mark.parametrize("midi", [48, 49, 60, 61, 70, 72])
def test_piano_hover_and_pressed_mapping_matches_keyboard_across_width(midi):
    layout = get_keyboard_layout(start_midi=48, num_keys=25)
    expected_key = next(key for key in layout if key["midi"] == midi)
    x = (expected_key["x_start"] + expected_key["x_end"]) / 2

    hover_key, pressed_target = get_piano_hover_and_target(
        layout, x, True, False, True
    )

    assert hover_key["midi"] == midi
    assert pressed_target["midi"] == midi
    assert hover_key["key_type"] == expected_key["key_type"]


def test_chords_and_progressions():
    diatonic = get_diatonic_chords(root="C", scale_type="major")
    assert len(diatonic) == 7
    assert diatonic[0]["symbol"] == "C"
    assert diatonic[1]["symbol"] == "Dm"

    prog = generate_progression("pop_epic", root="C", scale_type="major")
    assert len(prog["chords"]) == 4


def test_melody_and_exercise_scoring():
    motif = generate_melody_motif(root="C", scale_type="major", length=6, seed=42)
    assert len(motif["notes"]) == 6

    # Test scoring: 100% match
    expected = [60, 62, 64, 65]
    played = [60, 62, 64, 65]
    res = score_practice_attempt(expected, played)
    assert res["accuracy"] == 100.0

    # Partial match
    res_partial = score_practice_attempt(expected, [60, 64, 65])
    assert res_partial["accuracy"] == 75.0
