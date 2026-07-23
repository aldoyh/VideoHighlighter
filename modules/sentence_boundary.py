"""
sentence_boundary.py — Arabic & Latin script-aware boundary snapping for video highlights.

Ensures highlight clip boundaries land on natural sentence/word boundaries
instead of cutting mid-word or mid-sentence in Arabic dialogue.

Usage:
    from modules.sentence_boundary import snap_boundary_to_transcript, expand_to_sentence
    
    # Snap a hard cut point to the nearest transcript segment boundary
    new_boundary = snap_boundary_to_transcript(
        cut_time=45.3,
        transcript_segments=segments,
        side="end",        # snap an "end" boundary
        max_adjust=3.0,    # don't move more than 3 seconds
    )
    
    # Expand a region to encompass full sentences
    new_start, new_end = expand_to_sentence(
        start=45.0, end=50.0,
        transcript_segments=segments,
    )
"""

import re
from typing import List, Dict, Optional, Tuple


# ─── Arabic character range ───────────────────────────────────────────────
_ARABIC_RANGE = re.compile(r'[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]')

# Arabic sentence-ending punctuation (includes Arabic .، ؟ !)
_ARABIC_SENTENCE_END = re.compile(r'[.؟!\u06d4\u061f\u0021]$')

# Latin sentence-ending punctuation
_LATIN_SENTENCE_END = re.compile(r'[.!?]$')

# Combined
_SENTENCE_END = re.compile(r'[.!?\u06d4\u061f\u0021]$')


def _contains_arabic(text: str) -> bool:
    """Return True if the text contains Arabic script characters."""
    return bool(_ARABIC_RANGE.search(text))


# ─── Finding segment boundaries ────────────────────────────────────────────

def find_nearest_segment_boundary(
    time_sec: float,
    transcript_segments: List[Dict],
    side: str = "start",
    max_adjust: float = 3.0,
) -> float:
    """
    Find the nearest transcript segment boundary to *time_sec*.

    Args:
        time_sec: The hard cut time to adjust.
        transcript_segments: List of dicts with 'start' and 'end' keys.
        side: "start" to snap toward beginning of segments,
              "end" to snap toward end of segments.
        max_adjust: Maximum seconds to adjust (return original if no boundary within this).

    Returns:
        Adjusted time (same as input if no suitable boundary found).
    """
    if not transcript_segments:
        return time_sec

    best = time_sec
    best_dist = float('inf')

    for seg in transcript_segments:
        if side == "start":
            candidate = seg['start']
        elif side == "end":
            candidate = seg['end']
        else:
            # For "both", find whichever is closer
            dist_start = abs(seg['start'] - time_sec)
            dist_end = abs(seg['end'] - time_sec)
            if dist_start < dist_end:
                candidate = seg['start']
            else:
                candidate = seg['end']

        dist = abs(candidate - time_sec)
        if dist < best_dist and dist <= max_adjust:
            best_dist = dist
            best = candidate

    return best


def find_segment_boundary_forward(
    time_sec: float,
    transcript_segments: List[Dict],
    max_adjust: float = 5.0,
) -> float:
    """
    Find the NEXT segment boundary after *time_sec* (forward).
    This is useful when extending a cut point — extend to the next segment's end
    to include the complete thought.

    Returns original time_sec if no boundary within max_adjust seconds after it.
    """
    if not transcript_segments:
        return time_sec

    best = None
    for seg in transcript_segments:
        if seg['end'] > time_sec and seg['end'] - time_sec <= max_adjust:
            if best is None or seg['end'] < best:
                best = seg['end']
    return best if best is not None else time_sec


def find_segment_boundary_backward(
    time_sec: float,
    transcript_segments: List[Dict],
    max_adjust: float = 5.0,
) -> float:
    """
    Find the PREVIOUS segment boundary before *time_sec* (backward).
    Useful when a cut starts mid-word and we want to back up to a natural start.

    Returns original time_sec if no boundary within max_adjust seconds before it.
    """
    if not transcript_segments:
        return time_sec

    best = None
    for seg in transcript_segments:
        if seg['start'] < time_sec and time_sec - seg['start'] <= max_adjust:
            if best is None or seg['start'] > best:
                best = seg['start']
    return best if best is not None else time_sec


# ─── Sentence detection within segments ─────────────────────────────────────

def is_sentence_end(text: str) -> bool:
    """
    Check if text ends with a sentence-ending punctuation mark.
    Handles both Latin and Arabic punctuation.
    """
    text = text.strip()
    if not text:
        return False
    return bool(_SENTENCE_END.search(text[-1:]))


def is_sentence_start(text: str) -> bool:
    """
    Check if text starts like a new sentence (capital letter for Latin,
    or any content for Arabic since Arabic has no case distinction).
    For Arabic, we consider any non-empty text as potentially starting a sentence
    unless it looks like a continuation.
    """
    text = text.strip()
    if not text:
        return False
    # Latin: starts with uppercase
    if text[0].isupper():
        return True
    # Arabic: check if previous segment ended with punctuation
    # (caller should provide context)
    return bool(_ARABIC_RANGE.search(text))


# ─── Smart boundary snapping ─────────────────────────────────────────────────

def snap_boundary_to_transcript(
    cut_time: float,
    transcript_segments: List[Dict],
    side: str = "end",
    max_adjust: float = 3.0,
    prefer_sentence_end: bool = True,
) -> float:
    """
    Snap a hard cut time to the nearest natural boundary in the transcript.

    Strategy (order of preference):
    1. If a segment boundary exists near the cut time (±max_adjust), use it.
    2. If prefer_sentence_end and the nearest segment ends with punctuation,
       strongly prefer that boundary.
    3. Otherwise keep the original cut time.

    Args:
        cut_time: The mathematically computed cut point (seconds).
        transcript_segments: Whisper transcript segments.
        side: "start" to snap backward, "end" to snap forward.
        max_adjust: Max seconds to adjust.
        prefer_sentence_end: If True, prefer boundaries at sentence-end punctuation.

    Returns:
        Adjusted time in seconds.
    """
    if not transcript_segments:
        return cut_time

    # Sort segments by start time for efficient lookup
    sorted_segs = sorted(transcript_segments, key=lambda s: s['start'])

    # Find the segment that contains or is nearest to cut_time
    containing_seg = None
    nearest_before = None
    nearest_after = None

    for seg in sorted_segs:
        if seg['start'] <= cut_time <= seg['end']:
            containing_seg = seg
            break
        elif seg['end'] < cut_time:
            nearest_before = seg
        elif seg['start'] > cut_time and nearest_after is None:
            nearest_after = seg

    if side == "start":
        # When snapping start, we want to NOT cut into a word.
        # Preference: segment start that's slightly before cut_time
        if containing_seg is not None:
            # Cut is inside a segment — snap to segment start
            if cut_time - containing_seg['start'] <= max_adjust:
                return containing_seg['start']
        if nearest_after is not None:
            if nearest_after['start'] - cut_time <= max_adjust:
                return nearest_after['start']
        if nearest_before is not None:
            if cut_time - nearest_before['start'] <= max_adjust:
                return nearest_before['start']
        return cut_time

    elif side == "end":
        # When snapping end, we want to NOT leave a word half-spoken.
        # Preference: segment end that's slightly after cut_time
        if containing_seg is not None:
            # Cut is inside a segment — snap to segment end
            if containing_seg['end'] - cut_time <= max_adjust:
                if prefer_sentence_end and is_sentence_end(containing_seg.get('text', '')):
                    return containing_seg['end']
                elif containing_seg['end'] - cut_time <= max_adjust * 0.7:
                    return containing_seg['end']
        if nearest_before is not None:
            if cut_time - nearest_before['end'] <= max_adjust:
                if prefer_sentence_end and is_sentence_end(nearest_before.get('text', '')):
                    return nearest_before['end']
                elif cut_time - nearest_before['end'] <= max_adjust * 0.7:
                    return nearest_before['end']
        if nearest_after is not None:
            if nearest_after['end'] - cut_time <= max_adjust:
                if prefer_sentence_end and is_sentence_end(nearest_after.get('text', '')):
                    return nearest_after['end']
        return cut_time

    else:  # "both" — find closest boundary in either direction
        best = cut_time
        best_dist = float('inf')
        for seg in sorted_segs:
            for b in (seg['start'], seg['end']):
                dist = abs(b - cut_time)
                score = dist
                if is_sentence_end(seg.get('text', '')):
                    score *= 0.5  # Strong preference for sentence boundaries
                if score < best_dist and dist <= max_adjust:
                    best_dist = score
                    best = b
        return best


def expand_to_sentence(
    start: float,
    end: float,
    transcript_segments: List[Dict],
    max_expand: float = 5.0,
) -> Tuple[float, float]:
    """
    Expand a clip's boundaries to encompass complete sentences/thoughts.
    
    - If the start cuts into a segment, expand backward to segment start.
    - If the end cuts into a segment, expand forward to segment end (sentence boundary).
    - Caps expansion at max_expand seconds in each direction.

    Args:
        start, end: Current clip boundaries.
        transcript_segments: Whisper transcript segments.
        max_expand: Max seconds to expand in each direction.

    Returns:
        (new_start, new_end) tuple.
    """
    if not transcript_segments:
        return start, end

    new_start = start
    new_end = end

    # Expand start backward to nearest segment start
    for seg in transcript_segments:
        if seg['start'] < start < seg['end']:
            # We're cutting into this segment from the start — back up
            backup = start - seg['start']
            if backup <= max_expand:
                new_start = seg['start']
            break

    # If start still in the middle — check the nearest segment start
    if new_start == start:
        candidate_back = find_segment_boundary_backward(start, transcript_segments, max_expand)
        if candidate_back < start:
            new_start = candidate_back

    # Expand end forward to nearest sentence-ending segment end
    for seg in transcript_segments:
        if seg['start'] < end < seg['end']:
            # We're cutting into this segment from the end — go to end
            forward = seg['end'] - end
            if forward <= max_expand:
                if is_sentence_end(seg.get('text', '')):
                    new_end = seg['end']  # Strong: this is a sentence end
                elif forward <= max_expand * 0.5:
                    new_end = seg['end']  # Weaker: only expand if close
            break

    # If end still in the middle — check nearest segment end
    if new_end == end:
        candidate_forward = find_segment_boundary_forward(end, transcript_segments, max_expand)
        if candidate_forward > end:
            new_end = candidate_forward

    return new_start, new_end


def is_cut_safe(
    time_sec: float,
    transcript_segments: List[Dict],
    tolerance: float = 0.3,
) -> bool:
    """
    Check if a cut point is "safe" — meaning it lands within *tolerance*
    seconds of a transcript segment boundary (start or end), and thus
    is unlikely to cut mid-word.

    Returns True if the cut is safe (close to a boundary).
    """
    if not transcript_segments:
        return True  # Can't verify without transcript; assume safe

    for seg in transcript_segments:
        # Inside a segment = cutting into speech
        if seg['start'] + tolerance < time_sec < seg['end'] - tolerance:
            return False
        # Near a boundary = safe
        if abs(time_sec - seg['start']) <= tolerance or abs(time_sec - seg['end']) <= tolerance:
            return True

    # Not inside any segment (silence/visual-only) = safe
    return True


def find_safe_boundary(
    time_sec: float,
    transcript_segments: List[Dict],
    direction: str = "nearest",
    max_adjust: float = 5.0,
    tolerance: float = 0.3,
) -> float:
    """
    Find a safe cut boundary near *time_sec*.

    If *time_sec* is already safe, returns it as-is.
    Otherwise searches forward/backward/nearest for a segment boundary.

    Args:
        time_sec: The proposed cut time.
        transcript_segments: Whisper segments.
        direction: "forward", "backward", or "nearest".
        max_adjust: Max seconds to search.
        tolerance: How close to a boundary counts as "safe".

    Returns:
        Safe cut time (may be unchanged if already safe or no boundary found).
    """
    if is_cut_safe(time_sec, transcript_segments, tolerance):
        return time_sec

    best = time_sec
    best_dist = float('inf')

    for seg in transcript_segments:
        for b in (seg['start'], seg['end']):
            dist = abs(b - time_sec)
            if dist > max_adjust:
                continue
            if direction == "forward" and b <= time_sec:
                continue
            if direction == "backward" and b >= time_sec:
                continue
            if dist < best_dist:
                best_dist = dist
                best = b

    return best


def expand_clip_to_sentence_boundaries(
    clip_start: float,
    clip_end: float,
    transcript_segments: List[Dict],
    max_expand_per_side: float = 4.0,
) -> Tuple[float, float]:
    """
    High-level convenience: ensure a clip's start/end don't cut mid-word.

    - Snaps start backward to nearest segment start (or forward if backward unavailable).
    - Snaps end forward to nearest segment end (sentence boundary preferred).
    - Caps expansion at max_expand_per_side.

    Returns (new_start, new_end).
    """
    if not transcript_segments:
        return clip_start, clip_end

    sorted_segs = sorted(transcript_segments, key=lambda s: s['start'])

    new_start = clip_start
    new_end = clip_end

    # --- Snap start ---
    for seg in sorted_segs:
        if seg['start'] < clip_start < seg['end']:
            # Cut inside a segment — back up to segment start
            if clip_start - seg['start'] <= max_expand_per_side:
                new_start = seg['start']
            break
    if new_start == clip_start:
        # Try finding nearest segment start before this point
        best_start = clip_start
        for seg in sorted_segs:
            if seg['start'] < clip_start and clip_start - seg['start'] <= max_expand_per_side:
                best_start = seg['start']
        if best_start < clip_start:
            new_start = best_start

    # --- Snap end ---
    for seg in sorted_segs:
        if seg['start'] < clip_end < seg['end']:
            # Cut inside a segment — go to segment end
            forward = seg['end'] - clip_end
            if forward <= max_expand_per_side:
                # Strongly prefer if this is a sentence end
                if is_sentence_end(seg.get('text', '')):
                    new_end = seg['end']
                elif forward <= max_expand_per_side * 0.6:
                    new_end = seg['end']
            break
    if new_end == clip_end:
        # Try finding nearest segment end after this point
        best_end = clip_end
        for seg in sorted_segs:
            if seg['end'] > clip_end and seg['end'] - clip_end <= max_expand_per_side:
                if is_sentence_end(seg.get('text', '')):
                    best_end = seg['end']
                    break  # sentence end is ideal
                elif seg['end'] - clip_end < abs(best_end - clip_end):
                    best_end = seg['end']
        if best_end > clip_end:
            new_end = best_end

    return new_start, new_end