"""Rewrites the structure-start scan onto the generator's own per-chunk query.

A client chunk carries `structure_refs` only when the server sent them; iterating those
references found nothing, so `/minihud structure all` always answered 0. The locator answers
per chunk straight from the generator, which is what the client also needs.
"""
import pathlib
import sys

PATH = pathlib.Path("crates/sunrise-gameplay/src/game/modding/native_level_refs.rs")
HEAD = "    pub(in crate::game) fn level_structure_starts_in_chunks("
TAIL = "        Some(out)\n    }\n"
NEW = '''    pub(in crate::game) fn level_structure_starts_in_chunks(
        &self,
        level: LevelRef,
        chunks: [i32; 4],
        structure: &str,
    ) -> Option<Vec<mod_api::StructureStartInfo>> {
        // The starts come from the seed through the generator, not from a loaded chunk, so no
        // world guard is needed here: asking for the world refused every query on the client
        // and left the scan with nothing at all.
        let names = self.structure_names(&normalized_selector(structure));
        let active = level.dimension() == self.common.dim.key();
        let locator = if active {
            self.common.end.locator()
        } else {
            self.server.levels.0.parked_locator_of(level.dimension_id())
        }
        .or_else(|| self.common.end.locator())
        .or_else(|| self.server.levels.0.parked_locator_of(level.dimension_id()))?;
        // `*` is the diagnostics wildcard: every start the generator reports here, whatever its
        // name, so a caller can tell "no structure nearby" from "the filter matched nothing".
        let all = structure == "*";
        let wanted = |id: &str| all || names.iter().any(|name| name == id);
        let mut out: Vec<mod_api::StructureStartInfo> = Vec::new();
        for cx in chunks[0]..=chunks[2] {
            for cz in chunks[1]..=chunks[3] {
                // The generator's own answer for the chunk, which does not need the chunk's
                // structure references a client chunk usually never receives.
                for start in locator.starts_at(cx, cz) {
                    if !wanted(&start.name) {
                        continue;
                    }
                    let b = start.bounding_box;
                    if out
                        .iter()
                        .any(|s| s.structure == start.name && s.min == b.min && s.max == b.max)
                    {
                        continue;
                    }
                    let pieces = start
                        .pieces
                        .iter()
                        .map(|p| {
                            let pb = p.bounding_box();
                            mod_api::StructurePieceInfo::new(pb.min, pb.max)
                        })
                        .collect();
                    out.push(mod_api::StructureStartInfo::new(
                        start.name.clone(),
                        [cx << 4, 0, cz << 4],
                        b.min,
                        b.max,
                        pieces,
                    ));
                }
            }
        }
        // A client world's generator answers `starts_at` with nothing here, while `/locate`
        // does find the structure: when the per-chunk scan came out empty, ask the locator for
        // the nearest start of each name and take that chunk's own start, which is the same
        // placement the seed produces.
        if out.is_empty() && !names.is_empty() {
            let from = [chunks[0] << 4, 64, chunks[1] << 4];
            let radius = ((chunks[2] - chunks[0]).max(chunks[3] - chunks[1]) + 1).max(2);
            for name in &names {
                let Some((_, at)) = locator.locate(std::slice::from_ref(name), from, radius)
                else {
                    continue;
                };
                let (sx, sz) = (at[0] >> 4, at[2] >> 4);
                let Some(start) = locator.structure_start(name, sx, sz) else {
                    continue;
                };
                let b = start.bounding_box;
                if out
                    .iter()
                    .any(|s| s.structure == start.name && s.min == b.min && s.max == b.max)
                {
                    continue;
                }
                let pieces = start
                    .pieces
                    .iter()
                    .map(|p| {
                        let pb = p.bounding_box();
                        mod_api::StructurePieceInfo::new(pb.min, pb.max)
                    })
                    .collect();
                out.push(mod_api::StructureStartInfo::new(
                    start.name.clone(),
                    [sx << 4, 0, sz << 4],
                    b.min,
                    b.max,
                    pieces,
                ));
            }
        }
        Some(out)
    }
'''

text = PATH.read_text()
at = text.find(HEAD)
if at < 0:
    sys.exit("structure scan: function not found")
end = text.find(TAIL, at)
if end < 0:
    sys.exit("structure scan: function end not found")
PATH.write_text(text[:at] + NEW + text[end + len(TAIL):])
print("structure scan: rewritten onto the generator query")
