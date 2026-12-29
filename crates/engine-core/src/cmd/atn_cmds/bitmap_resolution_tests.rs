//! #29376: a Bitmap step's Output resolution is the conversion's own, which picks the nearest pixel, not a bicubic
//! Image Size before it.

use super::*;
use crate::actions_cmds::ActionStep;

const CMD: &str = "image.mode.bitmap";

fn ppi(value: f64) -> D {
    D::UnitFloat { unit: *b"#Rsl", value }
}

/// An action file "A" with one Convert Mode event to Bitmap.
fn recorded(method: &str, resolution: Option<f64>) -> Vec<u8> {
    let mut options = desc("BtmM");
    if let Some(r) = resolution {
        options = options.with("Rslt", ppi(r));
    }
    let d = desc("null").with("T   ", D::Descriptor(options.with("Mthd", enm("Mthd", method))));
    let item = AtnItem { event: AtnEvent::Code(*b"CnvM"), dictionary: b"Convert Mode".to_vec(), descriptor: Some(d), ..Default::default() };
    let action = AtnAction { name: UnicodeString::new_nul("A"), items: vec![item], ..Default::default() };
    atn::write(&AtnFile { name: UnicodeString::new_nul("Set"), actions: vec![action], ..Default::default() }).unwrap()
}

fn imported(bytes: &[u8]) -> Vec<ActionStep> {
    import(bytes).unwrap().actions.remove(0).steps
}

fn exported(params: Value) -> Option<Vec<u8>> {
    let action = Action { name: "A".into(), steps: vec![ActionStep::new(CMD, params)], ..Default::default() };
    export("Set", &[&action], &[], false).ok().map(|(bytes, _)| bytes)
}

/// The output resolution the file's event holds.
fn event_resolution(bytes: &[u8]) -> Option<D> {
    let d = atn::parse(bytes).unwrap().actions.remove(0).items.remove(0).descriptor.unwrap();
    let Some(D::Descriptor(options)) = d.get("T   ") else { panic!("no options") };
    options.get("Rslt").cloned()
}

/// A 24 x 18 px grayscale document at 72 ppi with a gray background and hard-edged black and white bars.
fn bars() -> Session {
    let mut s = crate::session();
    s.execute("file.new", json!({"width": 24, "height": 18, "resolution": 72, "background": "#6e6e6e"})).unwrap();
    s.execute("image.mode.grayscale", json!({})).unwrap();
    s.edit("bars", |doc, active| {
        let surface = doc.layer_mut(active.unwrap()).unwrap().surface_mut().unwrap();
        for (x, gray) in [(3, 0.0), (8, 1.0), (13, 0.0), (20, 1.0)] {
            surface.fill_rect(photocraft_geom::Rect::new(x, 2, x + 2, 15), &[gray, 1.0]);
        }
        Ok(())
    })
    .unwrap();
    s
}

/// The converted document's size, resolution and pixels.
fn result(s: &Session) -> (photocraft_geom::Size, f32, Vec<f32>) {
    let doc = &s.active().unwrap().doc;
    (doc.size, doc.resolution_dpi, doc.layers[0].surface().unwrap().read_region(doc.bounds()))
}

#[test]
fn playing_a_bitmap_step_with_an_output_resolution_equals_the_command_with_it() {
    for (event, method) in [("Thrh", "threshold"), ("PtnD", "pattern")] {
        for resolution in [36.0, 72.0, 100.0, 144.0, 216.0] {
            let mut played = bars();
            played.execute("actions.load", json!({"data": photocraft_paint::tile::b64_encode(&recorded(event, Some(resolution)))})).unwrap();
            played.execute("actions.play", json!({"action": "A"})).unwrap();
            let mut direct = bars();
            direct.execute(CMD, json!({"method": method, "resolution": resolution})).unwrap();
            assert_eq!(result(&played), result(&direct), "{method} at {resolution} ppi");
        }
    }
}

#[test]
fn a_bitmap_step_keeps_its_output_resolution_in_both_directions() {
    for (event, method) in [("Thrh", "threshold"), ("PtnD", "pattern"), ("DfnD", "diffusion")] {
        let params = json!({"method": method, "resolution": 144});
        assert_eq!(imported(&recorded(event, Some(144.0))), vec![ActionStep::new(CMD, params.clone())]);
        let bytes = exported(params.clone()).unwrap();
        assert_eq!(event_resolution(&bytes), Some(ppi(144.0)));
        assert_eq!(imported(&bytes), vec![ActionStep::new(CMD, params)]);
    }
    assert!(exported(json!({"method": "threshold", "resolution": "144"})).is_none(), "a value the event can't hold is refused");
}

#[test]
fn a_bitmap_step_without_an_output_resolution_stays_without_it() {
    let plain = json!({"method": "threshold"});
    assert_eq!(imported(&recorded("Thrh", None)), vec![ActionStep::new(CMD, plain.clone())]);
    for params in [plain, json!({"method": "threshold", "resolution": null})] {
        assert_eq!(event_resolution(&exported(params).unwrap()), None);
    }
}
