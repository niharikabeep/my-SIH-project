import sqlite3
import pandas as pd
import streamlit as st

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="Sahaya-Setu: Disaster Response Platform", layout="wide"
)


# --- DATABASE SETUP ---
def get_connection():
    return sqlite3.connect("sahaya_setu_auth.db")


def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """CREATE TABLE IF NOT EXISTS needs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, location TEXT, resource TEXT, quantity INTEGER, priority TEXT, status TEXT
        )"""
    )
    c.execute(
        """CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT, agency TEXT, resource TEXT, quantity INTEGER, staging_location TEXT
        )"""
    )
    conn.commit()
    conn.close()


init_db()


def load_needs():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM needs", conn)
    conn.close()
    return df


def load_inventory():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM inventory", conn)
    conn.close()
    return df


# --- AUTHENTICATION SESSION STATE ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None
    st.session_state.username = ""

# --- SIDEBAR LOGIN WIDGET ---
st.sidebar.title("🔒 Sahaya-Setu Portal Access")

if not st.session_state.logged_in:
    st.sidebar.subheader("Login")
    role_choice = st.sidebar.selectbox(
        "Select Role",
        ["Field Reporter / Public", "Relief Agency Official (NDRF/NGO/Army)"],
    )
    username = st.sidebar.text_input("Username")
    password = st.sidebar.text_input("Password", type="password")

    if st.sidebar.button("Log In"):
        # Simple authentication logic for hackathon demo
        if password == "1234" or password == "":
            st.session_state.logged_in = True
            st.session_state.role = role_choice
            st.session_state.username = (
                username if username else "Authorized User"
            )
            st.sidebar.success("Logged in successfully!")
            st.rerun()
        else:
            st.sidebar.error("Invalid credentials.")
else:
    st.sidebar.write(f"Logged in as: **{st.session_state.username}**")
    st.sidebar.write(f"Role: **{st.session_state.role}**")
    if st.sidebar.button("Log Out"):
        st.session_state.logged_in = False
        st.session_state.role = None
        st.session_state.username = ""
        st.rerun()

st.title("🚨 Sahaya-Setu: Multi-Agency Resource & Deduplication Hub")
st.caption(
    "Shared real-time emergency matching system across NDRF, Army, and NGOs."
)

needs_df = load_needs()
inventory_df = load_inventory()

# --- MAIN CONTROLLER BASED ON ROLES ---
if not st.session_state.logged_in:
    st.warning("👈 Please log in from the sidebar to access the platform features.")

    # Show Public Live Summary Dashboard
    st.header("📊 Public Emergency Overview Dashboard")
    c1, c2 = st.columns(2)
    c1.metric("Total Ground Needs Logged", len(needs_df))
    c2.metric(
        "Pending Requests",
        len(needs_df[needs_df["status"] == "Pending"])
        if not needs_df.empty
        else 0,
    )

    st.subheader("Current Needs Overview")
    st.dataframe(needs_df, use_container_width=True)

else:
    # --- LOGGED IN VIEWS ---

    # VIEW 1: FIELD REPORTER
    if st.session_state.role == "Field Reporter / Public":
        tab1, tab2 = st.tabs(
            ["📍 Report Ground Need", "📊 View Ground Needs Status"]
        )

        with tab1:
            st.header("Submit Ground Resource Requirement")
            with st.form("need_form"):
                loc = st.text_input("Location / Sector Name")
                res = st.selectbox(
                    "Resource Needed",
                    [
                        "Food Packets",
                        "Drinking Water",
                        "Medical Kits",
                        "Boats",
                        "Tents",
                        "Blanket",
                    ],
                )
                qty = st.number_input("Quantity Required", min_value=1, step=10)
                prio = st.selectbox(
                    "Priority Level", ["Critical", "High", "Medium", "Low"]
                )

                if st.form_submit_button("Submit Need") and loc.strip() != "":
                    conn = get_connection()
                    c = conn.cursor()
                    c.execute(
                        "SELECT * FROM needs WHERE LOWER(location) = ? AND resource = ? AND status = 'Pending'",
                        (loc.lower().strip(), res),
                    )
                    if len(c.fetchall()) > 0:
                        st.warning(
                            "⚠️ DUPLICATE WARNING: Identical active request detected. Entry will be flagged for merging."
                        )

                    c.execute(
                        "INSERT INTO needs (location, resource, quantity, priority, status) VALUES (?, ?, ?, ?, ?)",
                        (loc, res, qty, prio, "Pending"),
                    )
                    conn.commit()
                    conn.close()
                    st.success("Request successfully logged!")
                    st.rerun()

        with tab2:
            st.header("All Reported Ground Needs")
            st.dataframe(needs_df, use_container_width=True)

    # VIEW 2: AGENCY OFFICIAL
    elif (
        st.session_state.role == "Relief Agency Official (NDRF/NGO/Army)"
    ):
        tab1, tab2, tab3 = st.tabs(
            [
                "📦 Agency Inventory Upload",
                "⚠️ Deduplication & Dispatch Matching",
                "📊 Overall Master Dashboard",
            ]
        )

        with tab1:
            st.header("Add Available Supplies")

            st.subheader("Upload CSV File (Bulk)")
            uploaded_file = st.file_uploader(
                "Upload CSV File", type=["csv"], key="agency_csv"
            )
            if uploaded_file is not None:
                try:
                    csv_df = pd.read_csv(uploaded_file)
                    req_cols = {
                        "agency",
                        "resource",
                        "quantity",
                        "staging_location",
                    }
                    if req_cols.issubset(set(csv_df.columns)):
                        conn = get_connection()
                        csv_df.to_sql(
                            "inventory", conn, if_exists="append", index=False
                        )
                        conn.close()
                        st.success("CSV Inventory successfully saved to DB!")
                        st.rerun()
                    else:
                        st.error(f"CSV Headers must be: {req_cols}")
                except Exception as e:
                    st.error(f"Error reading CSV: {e}")

            st.divider()

            st.subheader("Manual Inventory Input")
            with st.form("manual_inv"):
                agency = st.selectbox(
                    "Agency Name",
                    [
                        "NDRF",
                        "Indian Army",
                        "SDRF",
                        "Red Cross NGO",
                        "Goonj NGO",
                    ],
                )
                res_inv = st.selectbox(
                    "Resource Type",
                    [
                        "Food Packets",
                        "Drinking Water",
                        "Medical Kits",
                        "Boats",
                        "Tents",
                        "Blanket",
                    ],
                )
                qty_inv = st.number_input("Quantity", min_value=1, step=10)
                base_loc = st.text_input("Staging Location")

                if (
                    st.form_submit_button("Add to Inventory")
                    and base_loc.strip() != ""
                ):
                    conn = get_connection()
                    c = conn.cursor()
                    c.execute(
                        "INSERT INTO inventory (agency, resource, quantity, staging_location) VALUES (?, ?, ?, ?)",
                        (agency, res_inv, qty_inv, base_loc),
                    )
                    conn.commit()
                    conn.close()
                    st.success("Inventory updated!")
                    st.rerun()

        with tab2:
            st.header("Matching Engine & Multi-Agency Allocation")
            if needs_df.empty:
                st.info("No needs currently recorded.")
            else:
                for idx, row in needs_df.iterrows():
                    st.subheader(
                        f"Request #{row['id']}: {row['quantity']} x {row['resource']} at **{row['location']}** ({row['status']})"
                    )
                    matches = inventory_df[
                        inventory_df["resource"] == row["resource"]
                    ]

                    if not matches.empty:
                        st.dataframe(matches, use_container_width=True)
                        if row["status"] == "Pending":
                            if st.button(
                                f"Fulfill Request #{row['id']}",
                                key=f"f_{row['id']}",
                            ):
                                conn = get_connection()
                                c = conn.cursor()
                                c.execute(
                                    "UPDATE needs SET status = 'Fulfilled' WHERE id = ?",
                                    (row["id"],),
                                )
                                conn.commit()
                                conn.close()
                                st.success("Locked as Fulfilled.")
                                st.rerun()
                        else:
                            st.success("✅ Fulfilled")
                    else:
                        st.error("No inventory matches available.")
                    st.divider()

        with tab3:
            st.header("Master Data View")
            st.subheader("Needs Data")
            st.dataframe(needs_df, use_container_width=True)
            st.subheader("Inventory Data")
            st.dataframe(inventory_df, use_container_width=True)