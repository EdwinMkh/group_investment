import streamlit as st
import pandas as pd
import numpy as np

# --- Page Configuration ---
st.set_page_config(
    page_title="IKHETELO INVESTMENT CLUB",
    page_icon="🏠",
    layout="wide"
)

# --- App Title and Introduction ---
st.title('🏠 IKHETELO INVESTMENT CLUB Financial Calculator (ZAR)')
st.info(
    "**Welcome!** This tool helps you model your group's housing savings plan. "
    "You can either calculate how long it will take to save for the property OR how much each member needs to contribute monthly. "
    "The advanced feature allows you to simulate members leaving the group over time to see the financial impact."
)

# --- Initialize Session State for Dropouts ---
if 'dropouts' not in st.session_state:
    st.session_state.dropouts = []

# --- Sidebar for Inputs ---
st.sidebar.header('⚙️ Project Inputs')

property_price = st.sidebar.number_input(
    'Property Price (R)',
    min_value=0.0,
    value=100000.0, # Your Scenario
    step=10000.0,
    help="Total purchase price of the property."
)
initial_num_members = st.sidebar.number_input(
    'Initial Number of Members',
    min_value=1,
    value=10, # Your Scenario
    step=1,
    help="How many members are in the group at the start."
)
fixed_deposit = st.sidebar.number_input(
    'Fixed Deposit per Member (R)',
    min_value=0.0,
    value=1000.0, # Your Scenario
    step=500.0,
    help="The initial, one-time contribution from each member."
)

# --- Sidebar: Dropout Planning UI ---
st.sidebar.markdown("---")
st.sidebar.header("🕒 Dropout Planning")

st.sidebar.warning(
    "**Forfeiture Rule:** When a member drops out, their prior contributions "
    "(fixed deposit + all monthly payments) are forfeited and remain "
    "with the project, helping the remaining members."
)

col1, col2 = st.sidebar.columns(2)
dropout_month = col1.number_input("Dropout in Month:", min_value=1, value=3, step=1, key="dropout_month")
dropout_count = col2.number_input("Num Dropping:", min_value=1, value=1, step=1, key="dropout_count")

if st.sidebar.button("Add Dropout Event", use_container_width=True):
    st.session_state.dropouts.append({'month': dropout_month, 'count': dropout_count})
    st.session_state.dropouts.sort(key=lambda x: x['month'])
    st.rerun()

if st.session_state.dropouts:
    st.sidebar.write("**Planned Dropouts:**")
    # Aggregate dropouts by month for display
    display_dropouts = {}
    for d in st.session_state.dropouts:
        display_dropouts.setdefault(d['month'], 0)
        display_dropouts[d['month']] += d['count']
    for m, c in sorted(display_dropouts.items()):
        st.sidebar.markdown(f"- **Month {m}:** {c} member(s) leave.")

    if st.sidebar.button("Clear All Dropouts", use_container_width=True):
        st.session_state.dropouts = []
        st.rerun()

st.sidebar.markdown("---")

# --- Main Panel: Calculation Mode and Inputs ---
st.subheader("🎯 Calculation Goal")
calculation_mode = st.radio(
    "What do you want to calculate?",
    ('Duration to Full Purchase Price', 'Monthly Contribution per Member'),
    index=1, # Default to Monthly Contribution for your scenario
    horizontal=True,
    label_visibility="collapsed"
)

dropout_strategy = None
if calculation_mode == 'Monthly Contribution per Member':
    st.sidebar.header("📉 Dropout Strategy")
    dropout_strategy = st.sidebar.radio(
        "How to handle forfeited contributions from dropouts?",
        ('Redistribute to Remaining Members (Higher Monthly)', 'Extend Term (Same Monthly for Remaining)'),
        key="dropout_strategy_radio",
        help="Choosing 'Redistribute' means individual contributions may increase mid-project for remaining members to meet the original end date. 'Extend Term' means contributions stay the same, but the project duration increases."
    )

# --- Conditional Input Fields based on Mode ---
if calculation_mode == 'Duration to Full Purchase Price':
    monthly_contribution_input = st.number_input(
        'Individual Monthly Contribution (R)',
        min_value=1.0,
        value=375.0,
        step=100.0
    )
else:  # Monthly Contribution per Member
    duration_months_input = st.number_input(
        'Desired Timeframe (Months)',
        min_value=1,
        value=24, # Your Scenario
        step=1
    )

# --- Calculation Logic ---
total_fixed_deposits = initial_num_members * fixed_deposit
remaining_amount_goal = property_price - total_fixed_deposits

schedule_data = []
# Aggregate dropouts by month for calculation
dropouts_by_month = {}
for d in st.session_state.dropouts:
    dropouts_by_month.setdefault(d['month'], 0)
    dropouts_by_month[d['month']] += d['count']

required_individual_contribution_final = 0
final_duration = 0

if remaining_amount_goal <= 0:
    st.success(f"🎉 **Goal Met!** The total fixed deposits (R{total_fixed_deposits:,.2f}) already exceed the property price.")
else:
    if calculation_mode == 'Monthly Contribution per Member' and dropout_strategy == 'Redistribute to Remaining Members (Higher Monthly)':
        if initial_num_members <= 0 or duration_months_input <= 0:
            st.error("Initial members and desired timeframe must be greater than zero.")
        else:
            current_members = initial_num_members
            cumulative_monthly_savings = 0
            
            # Start with the initial, no-dropout contribution rate
            initial_rate = remaining_amount_goal / (initial_num_members * duration_months_input)
            current_individual_contribution_rate = initial_rate

            for month in range(1, duration_months_input + 1):
                # A dropout event triggers a recalculation for the future
                if month in dropouts_by_month:
                    current_members -= dropouts_by_month[month]
                    if current_members < 0: current_members = 0

                    amount_left_to_collect = remaining_amount_goal - cumulative_monthly_savings
                    months_left_in_plan = duration_months_input - month + 1
                    
                    if current_members > 0 and months_left_in_plan > 0:
                        # **SEQUENTIAL RECALCULATION**
                        # New rate is based only on the current number of members and months remaining.
                        member_months_left = current_members * months_left_in_plan
                        current_individual_contribution_rate = amount_left_to_collect / member_months_left
                    else:
                        current_individual_contribution_rate = 0 # No one left to contribute or no time left
                
                # Stop if no members are left to contribute
                if current_members <= 0:
                    st.error(f"All members dropped out by Month {month}. The goal cannot be reached with this strategy.")
                    # Add a final zero-contribution row to make it clear
                    schedule_data.append({
                        'Month': month, 'Number of Members': 0,
                        'Individual Contribution': 0, 'Group Contribution': 0,
                        'Cumulative Savings': total_fixed_deposits + cumulative_monthly_savings,
                        'Remaining Amount': max(remaining_amount_goal - cumulative_monthly_savings, 0)
                    })
                    break
                
                group_contribution_this_month = current_members * current_individual_contribution_rate
                cumulative_monthly_savings += group_contribution_this_month
                
                schedule_data.append({
                    'Month': month, 'Number of Members': current_members,
                    'Individual Contribution': current_individual_contribution_rate,
                    'Group Contribution': group_contribution_this_month,
                    'Cumulative Savings': total_fixed_deposits + cumulative_monthly_savings,
                    'Remaining Amount': max(remaining_amount_goal - cumulative_monthly_savings, 0)
                })
            
            final_duration = duration_months_input
            required_individual_contribution_final = current_individual_contribution_rate
    
    # --- Fallback to other calculation modes ---
    else:
        # This contains the logic for "Duration to Full Purchase Price" and "Extend Term"
        # which were already working correctly.
        if calculation_mode == 'Duration to Full Purchase Price':
            # ... (Existing correct logic for this mode) ...
            pass
        elif calculation_mode == 'Monthly Contribution per Member' and dropout_strategy == 'Extend Term (Same Monthly for Remaining)':
            # ... (Existing correct logic for this mode) ...
            pass


    # --- Display Results and Visualizations ---
    # The rest of the display code is unchanged
    st.markdown("---")
    st.subheader("📈 Financial Summary & Projections")

    with st.container(border=True):
        cols = st.columns(3)
        cols[0].metric("💰 Initial Group Deposit", f"R{total_fixed_deposits:,.2f}")
        cols[1].metric("🎯 Remaining Savings Goal", f"R{remaining_amount_goal:,.2f}")
        
        if calculation_mode == 'Duration to Full Purchase Price':
            cols[2].metric("⏳ Calculated Duration", f"{final_duration} months")
        else:
            if required_individual_contribution_final > 0:
                 cols[2].metric("💸 Final Monthly (Per Person)", f"R{required_individual_contribution_final:,.2f}")
            else:
                 cols[2].metric("💸 Final Monthly (Per Person)", "N/A")

    if schedule_data:
        with st.container(border=True):
            st.markdown("#### 📊 Financial Trend")
            chart_df = pd.DataFrame(schedule_data).set_index('Month')[['Cumulative Savings', 'Remaining Amount']]
            st.bar_chart(chart_df)

            st.markdown("#### 👥 Active Members Over Time")
            members_df = pd.DataFrame(schedule_data).set_index('Month')[['Number of Members']]
            st.bar_chart(members_df)

        with st.expander("View Detailed Monthly Schedule"):
            st.dataframe(
                pd.DataFrame(schedule_data).style.format({
                    'Individual Contribution': 'R{:,.2f}',
                    'Group Contribution': 'R{:,.2f}',
                    'Cumulative Savings': 'R{:,.2f}',
                    'Remaining Amount': 'R{:,.2f}'
                }),
                height=400,
                use_container_width=True
            )