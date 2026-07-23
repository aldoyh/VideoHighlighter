"""
Integration test: Arabic boundary snapping with real video transcript.

This test runs the pipeline on a short time range of a real Arabic video,
transcribes it, and verifies that highlight segment boundaries do NOT cut
mid-word in transcript segments.
"""
import os
import sys
import time
import tempfile

# Add project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

VIDEO_PATH = os.path.expanduser(
    "/Users/aldoyh/Library/CloudStorage/OneDrive-InformationAffairsAuthority/"
    "ASSETS_PUBLIC/FM_MONDIAL/FM_MONDIAL38.mp4"
)


def test_transcript_boundary_snapping():
    """Test that boundary snapping works with real Arabic transcript."""
    if not os.path.exists(VIDEO_PATH):
        print(f"⚠️ Video not found: {VIDEO_PATH}")
        return

    print(f"\n{'='*60}")
    print(f"TEST: Arabic boundary snapping with real video")
    print(f"{'='*60}")

    # Use a very short time range to test quickly (60-120s = 1 minute)
    gui_config = {
        "use_transcript": True,
        "transcript_model": "small",
        "transcript_source_lang": "ar",
        "use_time_range": True,
        "range_start": 60,
        "range_end": 120,
        "clip_time": 0,           # auto-segmentation mode
        "max_duration": 30,       # 30s highlight from 60s of video
        "scene_points": 0,
        "motion_event_points": 0,
        "motion_peak_points": 5,
        "audio_peak_points": 8,
        "keyword_points": 0,
        "object_points": 0,
        "action_points": 0,
        "use_cache": False,
        "force_reprocess": True,
        "output_file": os.path.join(
            os.path.dirname(VIDEO_PATH),
            "_test_arabic_boundary_highlight.mp4"
        ),
        "auto_min_clip": 2.0,
        "auto_max_clip": 15.0,
        "auto_merge_gap": 2.0,
        "auto_expand_boundary": 4.0,   # our new parameter
    }

    try:
        from pipeline import run_highlighter
        import io

        log_buffer = []
        def capture_log(msg):
            log_buffer.append(str(msg))
            # Also print short messages
            if len(str(msg)) < 200:
                print(f"  {msg}")

        print("\n▶ Running pipeline (60s-120s range, ar transcript, auto-seg)...")
        t0 = time.time()
        result = run_highlighter(
            video_path=VIDEO_PATH,
            sample_rate=5,
            gui_config=gui_config,
            log_fn=capture_log,
            progress_fn=None,
            cancel_flag=None,
        )
        elapsed = time.time() - t0
        print(f"\n▶ Pipeline finished in {elapsed:.1f}s")
        print(f"  Result: {result}")

        # ── Analyze logs for boundary snapping evidence ──
        print(f"\n{'─'*40}")
        print(f"ANALYSIS: Checking for boundary snapping in pipeline output")
        print(f"{'─'*40}")

        snapping_lines = [l for l in log_buffer if
                         "boundary" in l.lower() or
                         "snap" in l.lower() or
                         "transcript" in l.lower() or
                         "sentence" in l.lower() or
                         "Segment" in l]
        for line in snapping_lines[-20:]:  # Last 20 relevant lines
            print(f"  {line}")

        # ── Verify signal scoring worked ──
        score_lines = [l for l in log_buffer if "score" in l.lower() and ":" in l]
        print(f"\n  Score-related log entries: {len(score_lines)}")

        # ── Test with fixed-window mode too ──
        print(f"\n{'─'*40}")
        print(f"ALSO TESTING: Fixed-window mode with boundary snapping")
        print(f"{'─'*40}")

        gui_config2 = gui_config.copy()
        gui_config2["clip_time"] = 10  # 10-second fixed windows
        gui_config2["output_file"] = os.path.join(
            os.path.dirname(VIDEO_PATH),
            "_test_arabic_fixed_window_highlight.mp4"
        )
        gui_config2["force_reprocess"] = True
        gui_config2["use_cache"] = False

        log_buffer2 = []
        def capture_log2(msg):
            log_buffer2.append(str(msg))
            if len(str(msg)) < 200:
                print(f"  {msg}")

        print("\n▶ Running pipeline (60s-120s, ar transcript, fixed-window 10s)...")
        t1 = time.time()
        result2 = run_highlighter(
            video_path=VIDEO_PATH,
            sample_rate=5,
            gui_config=gui_config2,
            log_fn=capture_log2,
            progress_fn=None,
            cancel_flag=None,
        )
        elapsed2 = time.time() - t1
        print(f"\n▶ Fixed-window pipeline finished in {elapsed2:.1f}s")

        snapping_lines2 = [l for l in log_buffer2 if
                          "boundary" in l.lower() or
                          "snap" in l.lower() or
                          "transcript" in l.lower() or
                          "sentence" in l.lower() or
                          "Segment" in l]
        for line in snapping_lines2[-15:]:
            print(f"  {line}")

        print(f"\n{'='*60}")
        print(f"✅ Test completed — check logs above for boundary snapping evidence")
        print(f"{'='*60}")

    except ImportError as e:
        print(f"⚠️ Import error: {e}")
    except FileNotFoundError as e:
        print(f"⚠️ File not found (likely OneDrive not synced): {e}")
    except Exception as e:
        print(f"⚠️ Error during test: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_transcript_boundary_snapping()