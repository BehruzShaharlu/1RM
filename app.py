import math
from collections import Counter

import pandas as pd
import streamlit as st

from db import get_history, init_db, log_lift


# ---------- INITIALIZATION & PAGE CONFIG ----------
st.set_page_config(
    page_title="1RM Calculator",
    page_icon="1RM",
    layout="centered",
    initial_sidebar_state="collapsed",
)

init_db()


# ---------- CONSTANTS & CONFIGURATION ----------
EXERCISE_MODIFIERS = {
    "Bench Press": {
        "default_w": 60.0,
        "max_w": 350.0,
        "step": 2.5,
        "modifier": 1.00,
    },
    "Squat": {
        "default_w": 80.0,
        "max_w": 450.0,
        "step": 2.5,
        "modifier": 1.01,
    },
    "Deadlift": {
        "default_w": 100.0,
        "max_w": 500.0,
        "step": 2.5,
        "modifier": 0.98,
    },
    "Overhead Press": {
        "default_w": 40.0,
        "max_w": 225.0,
        "step": 2.5,
        "modifier": 0.97,
    },
    "Other Lift": {
        "default_w": 25.0,
        "max_w": 450.0,
        "step": 2.5,
        "modifier": 1.00,
    },
}

RPE_TABLE = {
    1: {10: 100, 9.5: 98, 9: 96, 8.5: 94, 8: 92, 7.5: 90, 7: 88, 6.5: 86, 6: 84},
    2: {10: 96, 9.5: 94, 9: 92, 8.5: 91, 8: 89, 7.5: 87, 7: 85, 6.5: 84, 6: 82},
    3: {10: 92, 9.5: 91, 9: 89, 8.5: 88, 8: 86, 7.5: 85, 7: 83, 6.5: 82, 6: 80},
    4: {10: 89, 9.5: 88, 9: 86, 8.5: 85, 8: 83, 7.5: 82, 7: 81, 6.5: 79, 6: 78},
    5: {10: 86, 9.5: 85, 9: 84, 8.5: 82, 8: 81, 7.5: 80, 7: 78, 6.5: 77, 6: 76},
    6: {10: 84, 9.5: 83, 9: 81, 8.5: 80, 8: 79, 7.5: 77, 7: 76, 6.5: 75, 6: 73},
    7: {10: 81, 9.5: 80, 9: 79, 8.5: 77, 8: 76, 7.5: 75, 7: 74, 6.5: 72, 6: 71},
    8: {10: 79, 9.5: 78, 9: 76, 8.5: 75, 8: 74, 7.5: 73, 7: 71, 6.5: 70, 6: 69},
    9: {10: 76, 9.5: 75, 9: 74, 8.5: 73, 8: 71, 7.5: 70, 7: 69, 6.5: 68, 6: 67},
    10: {10: 74, 9.5: 73, 9: 72, 8.5: 70, 8: 69, 7.5: 68, 7: 67, 6.5: 66, 6: 65},
}

PLATE_OPTIONS = (25, 20, 15, 10, 5, 2.5, 1.25)
BAR_OPTIONS = (20.0, 15.0, 10.0)
TARGET_PERCENTAGES = (100, 95, 90, 85, 80, 75, 70, 65, 60)

REP_TARGETS = {
    100: "1",
    95: "2",
    90: "3-4",
    85: "5-6",
    80: "7-8",
    75: "9-10",
    70: "11-12",
    65: "13-15",
    60: "15-20",
}


# ---------- STYLING ----------
def inject_custom_css():
    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(180deg, #0e1117 0%, #14181f 100%);
        }

        h1, h2, h3 {
            font-family: 'Trebuchet MS', sans-serif;
        }

        div[data-testid="stMetricValue"] {
            font-size: 2.2rem;
            color: #ff4b4b;
        }

        div[data-testid="stMetricLabel"] {
            font-size: 0.95rem;
            opacity: 0.8;
        }

        .stButton > button {
            background-color: #ff4b4b;
            color: white;
            border-radius: 8px;
            border: none;
            padding: 0.5rem 1.2rem;
            font-weight: 600;
            font-size: 1rem;
            transition: all 0.2s ease-in-out;
            width: 100%;
        }

        .stButton > button:hover {
            background-color: #ff6b6b;
            transform: translateY(-2px);
        }

        .subhead {
            font-size: 1.3rem;
            font-weight: 700;
            margin-bottom: 0.8rem;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .result-note {
            padding: 0.65rem 0.8rem;
            border-radius: 8px;
            background: rgba(255, 255, 255, 0.04);
            margin-top: 0.5rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------- FORMULAS ----------
def epley(weight, reps):
    return weight * (1 + reps / 30)


def brzycki(weight, reps):
    return weight * 36 / (37 - reps) if reps < 37 else None


def lombardi(weight, reps):
    return weight * reps**0.10


def mayhew(weight, reps):
    return weight / (0.522 + 0.419 * math.exp(-0.055 * reps))


def wathan(weight, reps):
    return weight / (0.488 + 0.538 * math.exp(-0.075 * reps))


def estimate_1rm(weight, reps, modifier=1.0):
    """Estimate 1RM from a rep-max set using several formulas."""
    if reps == 1:
        return weight, ["Direct (1RM)"], None

    if reps <= 5:
        formulas = [
            ("Epley", epley(weight, reps)),
            ("Brzycki", brzycki(weight, reps)),
            ("Lombardi", lombardi(weight, reps)),
        ]
        warning = None
    elif reps <= 10:
        formulas = [
            ("Epley", epley(weight, reps)),
            ("Mayhew", mayhew(weight, reps)),
            ("Wathan", wathan(weight, reps)),
        ]
        warning = None
    else:
        formulas = [("Mayhew", mayhew(weight, reps))]
        warning = (
            "Estimates at 11-12 reps have higher variance (+/-10-15%). "
            "Use this as a rough guide."
        )

    valid_values = [(name, value) for name, value in formulas if value is not None]
    average = sum(value for _, value in valid_values) / len(valid_values)

    return average * modifier, [name for name, _ in valid_values], warning


def estimate_1rm_rpe(weight, reps, rpe, modifier=1.0):
    """Estimate 1RM from the RPE percentage table."""
    rpe = float(rpe)

    if reps not in RPE_TABLE or rpe not in RPE_TABLE[reps]:
        return None, [], "That reps/RPE combination isn't in the table."

    percentage = RPE_TABLE[reps][rpe]
    estimate = (weight / (percentage / 100)) * modifier

    return (
        estimate,
        [f"RPE Chart ({rpe:g} RPE, {reps} reps @ {percentage}%)"],
        None,
    )


# ---------- PLATE & WARM-UP HELPERS ----------
def round_to_increment(weight, increment=2.5):
    return round(weight / increment) * increment


def plates_needed(target_weight, bar_weight=20.0, available_plates=PLATE_OPTIONS):
    """Return plates per side and the closest achievable total weight."""
    target_weight = max(float(target_weight), float(bar_weight))

    per_side = (target_weight - bar_weight) / 2
    remaining = round(per_side, 2)
    plates = []

    for plate in available_plates:
        while remaining >= plate - 0.001:
            plates.append(plate)
            remaining = round(remaining - plate, 2)

    actual_weight = round(bar_weight + 2 * sum(plates), 2)
    return plates, actual_weight


def generate_warmup(working_weight, bar_weight=20.0):
    """Generate a simple ramp-up sequence without unnecessary fatigue."""
    percentages = (
        ("Empty Bar", None, "8-10 reps"),
        ("40%", 0.40, "5 reps"),
        ("55%", 0.55, "4 reps"),
        ("70%", 0.70, "3 reps"),
        ("85%", 0.85, "2 reps"),
        ("95%", 0.95, "1 rep"),
    )

    sets = []
    for label, percentage, reps in percentages:
        if percentage is None:
            weight = bar_weight
        else:
            weight = max(bar_weight, round_to_increment(working_weight * percentage))

        sets.append((label, weight, reps))

    # Avoid duplicate weights when the target is too light for a full ramp.
    deduplicated = []
    seen = set()

    for item in sets:
        key = (item[1], item[2])
        if key not in seen:
            deduplicated.append(item)
            seen.add(key)

    return deduplicated


def format_plate_load(plates):
    counts = Counter(plates)
    if not counts:
        return "Empty bar"

    return " + ".join(
        f"**{count}x {plate:g}kg**"
        for plate, count in sorted(counts.items(), reverse=True)
    )


# ---------- UI ----------
inject_custom_css()

st.markdown(
    """
    <div style="text-align: center; margin-bottom: 25px;">
        <h1 style="margin-bottom: 5px; font-size: 2.8rem;">One-Rep Max Calculator</h1>
        <p style="color: #a0a0a0; font-size: 1rem;">
            Estimate strength, calculate training weights, and track progress.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------- INPUTS ----------
with st.container(border=True):
    st.markdown(
        '<div class="subhead">Pick Exercise & Inputs</div>',
        unsafe_allow_html=True,
    )

    exercise = st.radio(
        "Exercise Type",
        options=list(EXERCISE_MODIFIERS),
        horizontal=True,
        label_visibility="collapsed",
    )

    config = EXERCISE_MODIFIERS[exercise]

    method = st.radio(
        "Estimation Method",
        options=["Reps to Failure", "RPE (Submaximal Set)"],
        horizontal=True,
        help=(
            "Reps to Failure uses rep-max formulas. "
            "RPE uses the percentage associated with the selected reps and RPE."
        ),
    )

    weight = st.number_input(
        f"Weight Lifted in kg ({exercise})",
        min_value=1.0,
        max_value=float(config["max_w"]),
        value=float(config["default_w"]),
        step=float(config["step"]),
    )

    if method == "Reps to Failure":
        reps = st.slider(
            "Repetitions (1-12 max)",
            min_value=1,
            max_value=12,
            value=5,
            step=1,
            help="Capped at 12 because rep-based 1RM estimates become less reliable at higher reps.",
        )

        est_1rm, formulas, warning = estimate_1rm(
            weight,
            reps,
            modifier=config["modifier"],
        )
        rpe = None

    else:
        col_reps, col_rpe = st.columns(2)

        with col_reps:
            reps = st.slider(
                "Repetitions performed",
                min_value=1,
                max_value=10,
                value=3,
                step=1,
            )

        with col_rpe:
            rpe = st.select_slider(
                "RPE (Rate of Perceived Exertion)",
                options=[6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0],
                value=8.0,
                help="10 = maximum effort; 8 = approximately 2 reps in reserve.",
            )

        est_1rm, formulas, warning = estimate_1rm_rpe(
            weight,
            reps,
            rpe,
            modifier=config["modifier"],
        )


# ---------- RESULTS ----------
if est_1rm is not None:
    with st.container(border=True):
        st.markdown(
            '<div class="subhead">Your Results</div>',
            unsafe_allow_html=True,
        )

        col_metric, col_details = st.columns([1, 1.2])

        with col_metric:
            delta = f"+{est_1rm - weight:.1f} kg vs set" if reps > 1 else "Direct 1RM"

            st.metric(
                label=f"Estimated {exercise} 1RM",
                value=f"{est_1rm:.1f} kg",
                delta=delta,
            )

        with col_details:
            st.markdown(f"**Formulas:** {', '.join(formulas)}")

            if config["modifier"] != 1.0:
                st.caption(
                    f"Includes a **{config['modifier']}x** exercise-specific multiplier."
                )

        if warning:
            st.warning(warning)

        if st.button("Save this lift to history", type="primary"):
            log_lift(exercise, weight, reps, round(est_1rm, 1))
            st.success(f"Saved {exercise} ({est_1rm:.1f} kg) to history.")

    # ---------- PLATE LOADING ----------
    with st.container(border=True):
        st.markdown(
            '<div class="subhead">Plate Loading Calculator</div>',
            unsafe_allow_html=True,
        )

        col_bar, col_pct = st.columns(2)

        with col_bar:
            bar_weight = st.selectbox(
                "Bar weight",
                options=BAR_OPTIONS,
                index=0,
                help="Standard Olympic bar is 20kg.",
            )

        with col_pct:
            target_pct = st.select_slider(
                "Target percentage of 1RM",
                options=TARGET_PERCENTAGES,
                value=100,
            )

        plate_target = round(est_1rm * target_pct / 100, 1)
        plates, actual_weight = plates_needed(plate_target, bar_weight)

        st.markdown(
            f"**Target:** `{plate_target:.1f} kg` → "
            f"**Achievable:** `{actual_weight:.1f} kg`"
        )

        st.markdown(f"**Per side:** {format_plate_load(plates)}")

        if abs(actual_weight - plate_target) > 0.01:
            difference = actual_weight - plate_target
            st.caption(
                f"Note: `{plate_target:.1f}kg` isn't precisely loadable with the "
                f"selected plates. Closest setup is `{difference:+.1f}kg` from target."
            )

    # ---------- WARM-UP ----------
    with st.container(border=True):
        st.markdown(
            '<div class="subhead">Warm-Up Generator</div>',
            unsafe_allow_html=True,
        )

        st.caption(f"Ramp-up sets leading to `{actual_weight:.1f} kg` target.")

        warmup_sets = generate_warmup(actual_weight, bar_weight)

        warmup_df = pd.DataFrame(
            [
                {
                    "Set": label,
                    "Weight (kg)": f"{weight_kg:g} kg",
                    "Reps": reps_target,
                }
                for label, weight_kg, reps_target in warmup_sets
            ]
        )

        st.dataframe(
            warmup_df,
            use_container_width=True,
            hide_index=True,
        )

    # ---------- HISTORY ----------
    with st.expander("📈 Progress History", expanded=False):
        history_exercise = st.selectbox(
            "View history for",
            options=list(EXERCISE_MODIFIERS),
            key="history_filter",
        )

        rows = get_history(history_exercise)

        if rows:
            history_df = pd.DataFrame(
                rows,
                columns=["Date", "Exercise", "Weight", "Reps", "Est. 1RM"],
            )

            history_df["Date"] = pd.to_datetime(
                history_df["Date"],
                errors="coerce",
            )

            history_df = history_df.sort_values("Date")

            st.line_chart(
                history_df,
                x="Date",
                y="Est. 1RM",
                use_container_width=True,
            )

            st.dataframe(
                history_df,
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption(
                f"No saved lifts for {history_exercise} yet — "
                "save one above to start tracking."
            )

    # ---------- TRAINING PERCENTAGES ----------
    with st.expander(
        "📊 Training Weight Percentages (100% to 50%)",
        expanded=False,
    ):
        percentage_rows = [
            {
                "Percentage": f"{pct}%",
                "Weight (kg)": f"{est_1rm * pct / 100:.1f} kg",
                "Approx. Rep Target": REP_TARGETS.get(pct, "20+"),
            }
            for pct in list(TARGET_PERCENTAGES) + [50]
        ]

        st.dataframe(
            percentage_rows,
            use_container_width=True,
            hide_index=True,
        )
else:
    st.error("Unable to calculate a 1RM from the selected inputs.")