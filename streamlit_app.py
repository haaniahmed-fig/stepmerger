import streamlit as st
import cadquery as cq
import tempfile
from pathlib import Path

st.set_page_config(
    page_title="STEP Merger",
    page_icon="🧩",
    layout="centered"
)

st.title("🧩 STEP Merger")
st.caption("Merges all bodies in an Altium STEP assembly into one unified solid via boolean union.")

st.divider()

uploaded_file = st.file_uploader(
    "Upload your Altium STEP file",
    type=["stp", "step"],
    help="Exported from Altium via File → Export → STEP 3D"
)

tolerance = st.slider(
    "Fusion tolerance (mm)",
    min_value=0.001,
    max_value=1.0,
    value=0.1,
    step=0.001,
    format="%.3f",
    help="Increase if bodies fail to fuse. 0.1 works well for most Altium exports."
)

if uploaded_file:
    st.info(f"📄 **{uploaded_file.name}** — {uploaded_file.size / 1024:.0f} KB")

    if st.button("▶ Run boolean union", type="primary", use_container_width=True):

        with tempfile.TemporaryDirectory() as tmp:
            input_path = Path(tmp) / uploaded_file.name
            output_path = Path(tmp) / (Path(uploaded_file.name).stem + "_merged.step")

            input_path.write_bytes(uploaded_file.read())

            with st.status("Processing...", expanded=True) as status:

                st.write("Loading STEP file...")
                try:
                    assembly = cq.importers.importStep(str(input_path))
                except Exception as e:
                    st.error(f"Failed to read STEP file: {e}")
                    st.stop()

                solids = assembly.solids().vals()
                body_count = len(solids)
                st.write(f"Found **{body_count}** solid bodies.")

                if body_count == 0:
                    st.error("No solid bodies found in the file.")
                    st.stop()

                elif body_count == 1:
                    st.write("Only one body — exporting as-is.")
                    merged = assembly

                else:
                    st.write(f"Fusing {body_count} bodies with tolerance {tolerance} mm...")
                    progress = st.progress(0)
                    result = solids[0]
                    failed = 0

                    for i, solid in enumerate(solids[1:], start=2):
                        try:
                            result = result.fuse(solid, fuzzyValue=tolerance)
                        except Exception as e:
                            st.warning(f"Body {i} could not be fused (skipped): {e}")
                            failed += 1
                        progress.progress((i - 1) / (body_count - 1))

                    if failed:
                        st.warning(f"{failed} body/bodies skipped.")

                    merged = cq.Workplane().add(result)

                st.write("Exporting merged STEP...")
                cq.exporters.export(merged, str(output_path), "STEP")

                final_bodies = merged.solids().size()
                status.update(label="✅ Done!", state="complete")

            col1, col2, col3 = st.columns(3)
            col1.metric("Input bodies", body_count)
            col2.metric("Output bodies", final_bodies)
            col3.metric("Tolerance", f"{tolerance} mm")

            st.divider()

            with open(output_path, "rb") as f:
                st.download_button(
                    label="⬇ Download merged STEP",
                    data=f,
                    file_name=output_path.name,
                    mime="application/octet-stream",
                    type="primary",
                    use_container_width=True
                )
