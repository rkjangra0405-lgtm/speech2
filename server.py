from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, text, inspect
from fastapi.responses import JSONResponse
import pandas as pd
import os
import re

app = FastAPI()

# Frontend se baat karne ke liye zaroori hai
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# 1. Database Connection (PostgreSQL)
# Reads from environment variable for deployment readiness
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://neondb_owner:npg_4LHx7ZjIFhGg@ep-long-sound-aov3c95q-pooler.c-2.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require")
engine = create_engine(DATABASE_URL)

DISTRICTS_LIST = []
DEFAULT_DISTRICTS = [
    'AMBALA', 'BHIWANI', 'CHARKHI DADRI', 'DABWALI', 'FARIDABAD', 'FATEHABAD',
    'GRP AMBALA CANTT', 'GURUGRAM', 'HANSI', 'HISAR', 'JHAJJAR', 'JIND',
    'KAITHAL', 'KARNAL', 'KURUKSHETRA', 'MAHENDERGARH', 'NUH', 'PALWAL',
    'PANCHKULA', 'PANIPAT', 'REWARI', 'ROHTAK', 'SIRSA', 'SONIPAT', 'YAMUNA NAGAR'
]

# 2. Startup: CSV files ko DB mein daalna
@app.on_event("startup")
async def setup_db():
    if not os.path.exists("./data_folder"):
        os.makedirs("./data_folder")
        print("📁 data_folder ban gaya hai. Isme apni CSV file dalein!")
        return

    for file in os.listdir("./data_folder"):
        if file.endswith(".csv"):
            # Check if file name contains "complaint" (case-insensitive)
            file_lower = file.lower()
            if 'complaint' in file_lower:
                df = pd.read_csv(f"./data_folder/{file}", encoding='utf-8-sig')
                df.to_sql("complaints", engine, if_exists="replace", index=False)
                print(f"✅ Complaints table updated: {file}")
                # Inspect the complaints table to see columns
                inspector = inspect(engine)
                columns = inspector.get_columns('complaints')
                print("Columns in complaints table:", [col['name'] for col in columns])
            else:
                df = pd.read_csv(f"./data_folder/{file}", encoding='latin1')
                table_name = os.path.splitext(file)[0].replace('-', '_')
                df.to_sql(table_name, engine, if_exists="replace", index=False)
                print(f"✅ Table {table_name} updated: {file}")

    # Dynamically populate districts list
    global DISTRICTS_LIST
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT \"districtName\" FROM districts"))
            DISTRICTS_LIST = [row[0] for row in result if row[0]]
            print("Loaded districts from DB:", DISTRICTS_LIST)
    except Exception as e:
        print("Error loading districts on startup:", e)

# Helper function to find a district name in the query using word boundaries
def find_district_in_query(query: str):
    query_lower = query.lower()
    districts = DISTRICTS_LIST if DISTRICTS_LIST else DEFAULT_DISTRICTS
    for district in districts:
        d_lower = district.lower()
        if re.search(r'\b' + re.escape(d_lower) + r'\b', query_lower):
            return district
    return None

# Helper function to get table schema info
def get_table_schema(table_name="complaints"):
    inspector = inspect(engine)
    columns = inspector.get_columns(table_name)
    return [col['name'] for col in columns]

# Get all available tables
def get_all_tables():
    inspector = inspect(engine)
    return inspector.get_table_names()

# Helper function to generate SQL from natural language with multi-table join support
def generate_sql_from_query(query: str, table_name: str = "complaints"):
    """
    Enhanced dynamic SQL generator with multi-table join support.
    
    IMPORTANT: To get the district name, always JOIN complaints with districts 
    on c."districtMasterId" = d."districtMasterId" and select d."districtName".
    The districtName in complaints table may be empty, so prefer the districts table.
    """
    query_lower = query.lower().strip()
    
    # Dynamic schema discovery
    inspector = inspect(engine)
    all_tables = inspector.get_table_names()
    
    table_schemas = {}
    for t in all_tables:
        columns = inspector.get_columns(t)
        table_schemas[t] = [col['name'] for col in columns]
        
    # Check if any external table is referenced in the query
    external_tables = [t for t in all_tables if t.startswith("external_")]
    primary_table = None
    
    for et in external_tables:
        short_name = et.replace("external_", "")
        # Match full name (external_sales) or friendly name (sales)
        if et in query_lower or short_name in query_lower:
            primary_table = et
            break
            
    # If no external table, check if any internal table other than complaints is referenced
    if not primary_table:
        for t in all_tables:
            if t == "complaints":
                continue
            t_lower = t.lower()
            friendly_t = t_lower.replace('_', ' ').replace('-', ' ')
            if t_lower in query_lower or friendly_t in query_lower:
                primary_table = t
                break
                
    # If still not determined, default to complaints (legacy behavior)
    if not primary_table or primary_table == "complaints":
        primary_table = "complaints"
        
        # --- Legacy Complaints Rule-based SQL Generator ---
        wants_district_name = any(word in query_lower for word in ['district name', 'district ka naam', 'जिला का नाम', 'which district'])
        wants_office_name = any(word in query_lower for word in ['office name', 'office ka naam', 'कार्यालय का नाम'])
        wants_ps_name = any(word in query_lower for word in ['police station', 'ps name', 'थाना', 'police station name'])
        
        # 1. Check for District Name in query
        matched_district = find_district_in_query(query_lower)
        
        # 2. Build WHERE clauses
        where_clauses = []
        
        # District Filter (searches both joined districtName and local addressDistrict / districtName)
        if matched_district:
            where_clauses.append(f'(d."districtName" ILIKE \'%{matched_district}%\' OR c."addressDistrict" ILIKE \'%{matched_district}%\' OR c."districtName" ILIKE \'%{matched_district}%\')')
            
        # Status Filter
        if 'pending' in query_lower or 'लंबित' in query_lower:
            where_clauses.append('(LOWER(c."statusOfComplaint") LIKE \'%pending%\' OR LOWER(c."statusRaw") LIKE \'%pending%\')')
        elif any(word in query_lower for word in ['disposed', 'solved', 'complete', 'निपटारा', 'हल', 'सुलझा']):
            where_clauses.append('(LOWER(c."statusOfComplaint") LIKE \'%disposed%\' OR LOWER(c."statusRaw") LIKE \'%disposed%\')')
            
        # Category / Subject / Common Keyword Filters
        if 'fraud' in query_lower or 'धोखा' in query_lower:
            where_clauses.append('(LOWER(c."complDesc") LIKE \'%fraud%\' OR LOWER(c."complDesc") LIKE \'%धोखा%\')')
        elif 'corruption' in query_lower or 'भ्रष्टाचार' in query_lower:
            where_clauses.append('(LOWER(c."complDesc") LIKE \'%corruption%\' OR LOWER(c."complDesc") LIKE \'%भ्रष्टाचार%\')')
        elif 'threat' in query_lower or 'धमकी' in query_lower:
            where_clauses.append('(LOWER(c."complDesc") LIKE \'%threat%\' OR LOWER(c."complDesc") LIKE \'%धमकी%\')')
        elif 'land' in query_lower or 'property' in query_lower or 'जमीन' in query_lower:
            where_clauses.append('(LOWER(c."complDesc") LIKE \'%land%\' OR LOWER(c."complDesc") LIKE \'%property%\' OR LOWER(c."complDesc") LIKE \'%जमीन%\')')
        elif 'woman' in query_lower or 'female' in query_lower or 'महिला' in query_lower:
            where_clauses.append('(LOWER(c."gender") = \'female\' OR LOWER(c."complDesc") LIKE \'%woman%\' OR LOWER(c."complDesc") LIKE \'%महिला%\')')
        elif 'murder' in query_lower or 'हत्या' in query_lower:
            where_clauses.append('(LOWER(c."complDesc") LIKE \'%murder%\' OR LOWER(c."complDesc") LIKE \'%हत्या%\')')
        elif 'theft' in query_lower or 'चोरी' in query_lower:
            where_clauses.append('(LOWER(c."complDesc") LIKE \'%theft%\' OR LOWER(c."complDesc") LIKE \'%चोरी%\')')
        else:
            # Custom keyword search extraction
            clean_query = re.sub(r'[^\w\s]', ' ', query_lower)
            stop_words = [
                'show', 'list', 'dikha', 'count', 'total', 'how many', 'pending', 'disposed', 'solved', 
                'complaints', 'complaint', 'in', 'of', 'for', 'about', 'and', 'the', 'a', 'me', 'kya', 
                'hai', 'ko', 'ki', 'se', 'total_count', 'number', 'find', 'search', 'by', 'all', 'recent', 
                'latest', 'district', 'districts', 'status', 'breakdown', 'count', 'from'
            ]
            if matched_district:
                clean_query = clean_query.replace(matched_district.lower(), '')
            for word in stop_words:
                clean_query = re.sub(r'\b' + re.escape(word) + r'\b', ' ', clean_query)
            clean_query = clean_query.strip()
            clean_query = re.sub(r'\s+', ' ', clean_query)
            if clean_query:
                words = [w for w in clean_query.split() if len(w) > 2]
                if words:
                    keyword_clauses = [f"CAST(c.\"complDesc\" AS TEXT) ILIKE '%{w}%'" for w in words]
                    where_clauses.append("(" + " OR ".join(keyword_clauses) + ")")
        
        # 3. Query Type Routing
        if 'status' in query_lower and any(word in query_lower for word in ['breakdown', 'count', 'total', 'group', '분류']):
            sql = f'''SELECT COALESCE(NULLIF(TRIM(c."statusOfComplaint"), ''), 'Unknown Status') as status, COUNT(*) as count 
FROM complaints c 
GROUP BY status 
ORDER BY count DESC'''
            return sql
        
        if 'district' in query_lower and any(word in query_lower for word in ['breakdown', 'count', 'total', 'group', 'top']):
            sql = f'''SELECT COALESCE(d."districtName", COALESCE(NULLIF(TRIM(c."addressDistrict"), ''), COALESCE(NULLIF(TRIM(c."districtName"), ''), 'Unknown District'))) as district_name, COUNT(*) as count 
FROM complaints c
LEFT JOIN districts d ON COALESCE(c."transferDistrictCd", c."districtMasterId") = d."districtMasterId"
GROUP BY district_name 
ORDER BY count DESC 
LIMIT 10'''
            return sql
            
        if any(word in query_lower for word in ['kitne', 'count', 'total', 'how many', 'संख्या', 'कुल']):
            sql = f'SELECT COUNT(*) as total_count FROM complaints c LEFT JOIN districts d ON COALESCE(c."transferDistrictCd", c."districtMasterId") = d."districtMasterId"'
            if where_clauses:
                sql += " WHERE " + " AND ".join(where_clauses)
            return sql
            
        # Default listing
        select_clause = 'c."complRegNum", c."complRegDt"'
        join_clauses = ' LEFT JOIN districts d ON COALESCE(c."transferDistrictCd", c."districtMasterId") = d."districtMasterId"'
        select_clause += ', COALESCE(d."districtName", COALESCE(NULLIF(TRIM(c."addressDistrict"), \'\'), COALESCE(NULLIF(TRIM(c."districtName"), \'\'), \'Unknown District\'))) as district_name'
        
        if wants_ps_name or ('police station' in query_lower and 'name' in query_lower):
            select_clause += ', ps."addressPs" as police_station_name'
            join_clauses += ' LEFT JOIN "police-stations" ps ON c."policeStationMasterId" = ps."policeStationMasterId"'
            
        select_clause += ', c."complDesc", c."statusOfComplaint"'
        
        sql = f'SELECT {select_clause} FROM complaints c{join_clauses}'
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        sql += ' ORDER BY c."complRegDt" DESC LIMIT 20'
        return sql

    else:
        # --- NEW Fully Dynamic SQL Generator (for External & Master tables) ---
        primary_cols = table_schemas[primary_table]
        
        # 1. Dynamic Join Matching based on common keys
        joins = []
        joined_tables = []
        for other_table in all_tables:
            if other_table == primary_table:
                continue
            other_cols = table_schemas[other_table]
            # Match columns
            for col_p in primary_cols:
                cp_norm = col_p.lower().replace('_', '').replace('-', '')
                for col_o in other_cols:
                    co_norm = col_o.lower().replace('_', '').replace('-', '')
                    # Join on common code/ID columns
                    if cp_norm == co_norm and len(cp_norm) > 2:
                        if cp_norm in ['districtid', 'districtmasterid', 'officecode', 'officemasterid', 'pscode', 'policestationmasterid', 'id', 'code']:
                            joins.append({
                                "table": other_table,
                                "primary_col": col_p,
                                "other_col": col_o
                            })
                            joined_tables.append(other_table)
                            break
        
        # 2. SELECT Items
        select_items = []
        for col in primary_cols[:8]:  # Limit primary cols to 8 to avoid UI clutter
            select_items.append(f'p."{col}"')
            
        # Join other descriptive names dynamically
        for join in joins:
            other_t = join["table"]
            other_cols = table_schemas[other_t]
            for col in other_cols:
                col_lower = col.lower()
                if any(x in col_lower for x in ['name', 'title', 'desc', 'address']) and 'id' not in col_lower and 'code' not in col_lower:
                    select_items.append(f'"{other_t}"."{col}" as "{other_t}_{col}"')
                    break
                    
        # 3. WHERE Clauses
        where_clauses = []
        
        # General Keyword search
        stop_words = [
            'show', 'list', 'dikha', 'count', 'total', 'how many', 'pending', 'disposed', 'solved', 
            'in', 'of', 'for', 'about', 'and', 'the', 'a', 'me', 'kya', 'hai', 'ko', 'ki', 'se', 
            'number', 'find', 'search', 'by', 'all', 'recent', 'latest', 'district', 'districts', 
            'status', 'breakdown', 'from', 'table', 'dataset', 'external'
        ]
        clean_query = re.sub(r'[^\w\s]', ' ', query_lower)
        # Strip table names
        for t in all_tables:
            clean_query = clean_query.replace(t.lower(), '')
            clean_query = clean_query.replace(t.lower().replace('external_', ''), '')
        for word in stop_words:
            clean_query = re.sub(r'\b' + re.escape(word) + r'\b', ' ', clean_query)
        clean_query = clean_query.strip()
        clean_query = re.sub(r'\s+', ' ', clean_query)
        
        if clean_query:
            words = [w for w in clean_query.split() if len(w) > 2]
            if words:
                word_clauses = []
                for w in words:
                    # Search text across primary columns
                    col_clauses = [f'CAST(p."{c}" AS TEXT) ILIKE \'%{w}%\'' for c in primary_cols]
                    word_clauses.append("(" + " OR ".join(col_clauses) + ")")
                where_clauses.append("(" + " AND ".join(word_clauses) + ")")
                
        # Status Filter detection in primary columns
        for col in primary_cols:
            col_lower = col.lower()
            if 'status' in col_lower:
                if 'pending' in query_lower or 'लंबित' in query_lower:
                    where_clauses.append(f"(LOWER(p.\"{col}\") LIKE '%pending%')")
                elif any(word in query_lower for word in ['disposed', 'solved', 'complete', 'निपटारा', 'हल', 'सुलझा']):
                    where_clauses.append(f"(LOWER(p.\"{col}\") LIKE '%disposed%' OR LOWER(p.\"{col}\") LIKE '%solved%' OR LOWER(p.\"{col}\") LIKE '%complete%')")
                    
        # 4. Route Query type
        is_count_query = any(word in query_lower for word in ['kitne', 'count', 'total', 'how many', 'संख्या', 'कुल'])
        
        # Group By check
        group_by_col = None
        if 'breakdown' in query_lower or 'group by' in query_lower or 'by' in query_lower:
            for col in primary_cols:
                col_lower = col.lower()
                if re.search(r'\b' + re.escape(col_lower) + r'\b', query_lower):
                    group_by_col = f'p."{col}"'
                    break
            if not group_by_col:
                for join in joins:
                    other_t = join["table"]
                    for col in table_schemas[other_t]:
                        col_lower = col.lower()
                        if re.search(r'\b' + re.escape(col_lower) + r'\b', query_lower):
                            group_by_col = f'"{other_t}"."{col}"'
                            break
                    if group_by_col:
                        break
                        
        # 5. SQL Build
        from_clause = f'"{primary_table}" p'
        for join in joins:
            from_clause += f' LEFT JOIN "{join["table"]}" ON p."{join["primary_col"]}" = "{join["table"]}"."{join["other_col"]}"'
            
        if is_count_query:
            sql = f'SELECT COUNT(*) as total_count FROM {from_clause}'
            if where_clauses:
                sql += " WHERE " + " AND ".join(where_clauses)
            return sql
        elif group_by_col:
            sql = f'SELECT {group_by_col} as group_name, COUNT(*) as count FROM {from_clause}'
            if where_clauses:
                sql += " WHERE " + " AND ".join(where_clauses)
            sql += f' GROUP BY group_name ORDER BY count DESC'
            return sql
        else:
            sql = f'SELECT {", ".join(select_items)} FROM {from_clause}'
            if where_clauses:
                sql += " WHERE " + " AND ".join(where_clauses)
                
            # Ordering
            date_col = next((c for c in primary_cols if 'date' in c.lower() or 'dt' in c.lower()), None)
            id_col = next((c for c in primary_cols if 'id' in c.lower() or 'num' in c.lower() or 'code' in c.lower()), None)
            if date_col:
                sql += f' ORDER BY p."{date_col}" DESC'
            elif id_col:
                sql += f' ORDER BY p."{id_col}" DESC'
            sql += ' LIMIT 20'
            return sql

# Generate a friendly response based on query and results
def generate_bot_reply(query: str, data: list, sql: str):
    query_lower = query.lower()
    count = len(data)
    
    # Identify which table was queried from SQL
    table_name = "complaints"
    try:
        inspector = inspect(engine)
        all_tables = inspector.get_table_names()
        for t in all_tables:
            if f'FROM "{t}"' in sql or f'FROM {t}' in sql:
                table_name = t
                break
    except Exception as e:
        print("Error identifying table in bot reply:", e)
        
    # Context-aware reply for external datasets
    if table_name.startswith("external_"):
        friendly_name = table_name.replace("external_", "").replace("_", " ").title()
        if 'count' in query_lower or 'kitne' in query_lower or 'total' in query_lower or 'how many' in query_lower:
            if count > 0:
                if 'total_count' in data[0]:
                    return f"Found a total of {data[0]['total_count']} records in the external dataset '{friendly_name}'."
                elif 'count' in data[0]:
                    return f"Found {data[0]['count']} records in the external dataset '{friendly_name}'."
            return f"Found {count} records in the external dataset '{friendly_name}'."
            
        if count == 0:
            return f"No records found in external dataset '{friendly_name}' for this query."
        if count == 1:
            return f"Found 1 record in external dataset '{friendly_name}':"
        return f"Found {count} records in external dataset '{friendly_name}'. Here are the results:"

    # Default legacy Hindi replies for complaints
    matched_district = find_district_in_query(query_lower)
    
    if matched_district:
        try:
            with engine.connect() as conn:
                total_sql = f'''SELECT COUNT(*) FROM complaints c LEFT JOIN districts d ON COALESCE(c."transferDistrictCd", c."districtMasterId") = d."districtMasterId" WHERE (d."districtName" ILIKE '%{matched_district}%' OR c."addressDistrict" ILIKE '%{matched_district}%' OR c."districtName" ILIKE '%{matched_district}%')'''
                pending_sql = f'''SELECT COUNT(*) FROM complaints c LEFT JOIN districts d ON COALESCE(c."transferDistrictCd", c."districtMasterId") = d."districtMasterId" WHERE (d."districtName" ILIKE '%{matched_district}%' OR c."addressDistrict" ILIKE '%{matched_district}%' OR c."districtName" ILIKE '%{matched_district}%') AND (LOWER(c."statusOfComplaint") LIKE '%pending%' OR LOWER(c."statusRaw") LIKE '%pending%')'''
                
                total_res = conn.execute(text(total_sql)).fetchone()[0]
                pending_res = conn.execute(text(pending_sql)).fetchone()[0]
                
            if not any(word in query_lower for word in ['kitne', 'count', 'total', 'how many', 'संख्या', 'कुल']):
                return f"{matched_district} में कुल {total_res} शिकायतें हैं, जिनमें से {pending_res} लंबित (Pending) हैं। यहाँ {count} परिणाम हैं:"
        except Exception as e:
            print("Error generating district summary:", e)
            
    if 'count' in query_lower or 'kitne' in query_lower or 'total' in query_lower or 'how many' in query_lower:
        if count > 0:
            if 'total_count' in data[0]:
                return f"कुल {data[0]['total_count']} रिकॉर्ड मिले हैं।"
            elif 'count' in data[0]:
                return f"कुल {data[0]['count']} रिकॉर्ड मिले हैं।"
        return f"कुल {count} रिकॉर्ड मिले हैं।"
    
    if count == 0:
        return "इस query के लिए कोई डेटा नहीं मिला। कृपया अलग query try करें।"
    
    if count == 1:
        return f"1 रिकॉर्ड मिला है।"
    
    return f"{count} रिकॉर्ड मिले हैं। यहाँ कुछ परिणाम हैं:"

# 3. Chat API: Enhanced natural language to SQL
@app.post("/api/chat")
async def chat(payload: dict):
    msg = payload.get("message", "")
    
    if not msg.strip():
        return {
            "bot_reply": "कृपया कोई प्रश्न पूछें।",
            "generated_sql": "-- No query provided",
            "table_data": []
        }
    
    try:
        # Generate SQL from natural language
        sql_query = generate_sql_from_query(msg)
        
        # Execute the query
        with engine.connect() as conn:
            result = conn.execute(text(sql_query))
            columns = result.keys()
            data = []
            for row in result:
                data.append(dict(zip(columns, row)))
        
        # Generate bot reply
        bot_reply = generate_bot_reply(msg, data, sql_query)
        
        return {
            "bot_reply": bot_reply,
            "generated_sql": sql_query,
            "table_data": data
        }
    except Exception as e:
        return {
            "bot_reply": f"Query execute करने में error आया: {str(e)}",
            "generated_sql": f"-- Error: {str(e)}",
            "table_data": []
        }

# 4. File Upload API
@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    is_external: bool = Form(False),
    replace_table: str = Form(None)
):
    try:
        # Validate file extension
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are allowed")
        
        # Read raw content
        content = await file.read()
        df = pd.read_csv(pd.io.common.BytesIO(content))
        file_columns = list(df.columns)
        
        if is_external:
            if replace_table:
                # Ensure the replace_table begins with external_
                table_name = replace_table if replace_table.startswith("external_") else f"external_{replace_table}"
            else:
                name = os.path.splitext(file.filename)[0]
                normalized = re.sub(r'[^a-zA-Z0-9_]', '_', name.lower())
                normalized = re.sub(r'_+', '_', normalized).strip('_')
                table_name = f"external_{normalized}"
            
            # Save file to data_folder to persist across server restarts
            file_path = os.path.join("./data_folder", f"{table_name}.csv")
            with open(file_path, "wb") as f:
                f.write(content)
                
            # Create/replace isolated table
            df.to_sql(table_name, engine, if_exists="replace", index=False)
            action = f"stored in external dataset {table_name}"
            
        else:
            # Internal upload logic
            if replace_table:
                table_name = replace_table
                filename_map = {
                    "complaints": "complaints.csv",
                    "districts": "districts.csv",
                    "offices": "offices.csv",
                    "police_stations": "police-stations.csv",
                    "police-stations": "police-stations.csv"
                }
                standard_filename = filename_map.get(table_name, file.filename)
                file_path = os.path.join("./data_folder", standard_filename)
                with open(file_path, "wb") as f:
                    f.write(content)
                df.to_sql(table_name, engine, if_exists="replace", index=False)
                action = f"replaced internal dataset {table_name}"
            else:
                # Legacy matching columns check
                existing_columns = get_table_schema("complaints")
                common_columns = set(file_columns) & set(existing_columns)
                
                if len(common_columns) >= 5:
                    table_name = "complaints"
                    file_path = os.path.join("./data_folder", "complaints.csv")
                    with open(file_path, "wb") as f:
                        f.write(content)
                    df.to_sql("complaints", engine, if_exists="append", index=False)
                    action = "appended to complaints table"
                else:
                    table_name = os.path.splitext(file.filename)[0].replace('-', '_').replace(' ', '_')
                    file_path = os.path.join("./data_folder", f"{table_name}.csv")
                    with open(file_path, "wb") as f:
                        f.write(content)
                    df.to_sql(table_name, engine, if_exists="replace", index=False)
                    action = f"created new table: {table_name}"
        
        return {
            "success": True,
            "message": f"File uploaded successfully and {action}",
            "filename": file.filename,
            "table_name": table_name,
            "rows": len(df),
            "columns": file_columns
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading file: {str(e)}")

# 5. Get available tables info
@app.get("/api/tables")
async def get_tables():
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    table_info = []
    
    for table in tables:
        columns = inspector.get_columns(table)
        row_count_query = text(f"SELECT COUNT(*) as count FROM {table}")
        with engine.connect() as conn:
            result = conn.execute(row_count_query)
            row = result.fetchone()
            count = row[0] if row else 0
        
        table_info.append({
            "name": table,
            "columns": [col['name'] for col in columns],
            "row_count": count
        })
    
    return {"tables": table_info}

# 6. Debug endpoint to get columns
@app.get("/api/debug/columns")
async def get_columns():
    inspector = inspect(engine)
    columns = inspector.get_columns('complaints')
    return {"columns": [col['name'] for col in columns]}

# 7. Debug endpoint to get sample data
@app.get("/api/debug/sample")
async def get_sample_data():
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT * FROM complaints LIMIT 2"))
            columns = result.keys()
            data = []
            for row in result:
                data.append(dict(zip(columns, row)))
        return {"sample_data": data}
    except Exception as e:
        return {"error": str(e)}

# 8. Debug endpoint to check status values
@app.get("/api/debug/status-values")
async def get_status_values():
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT DISTINCT \"statusOfComplaint\", \"statusRaw\" FROM complaints LIMIT 20"))
            columns = result.keys()
            data = []
            for row in result:
                data.append(dict(zip(columns, row)))
        return {"status_values": data}
    except Exception as e:
        return {"error": str(e)}

# 9. Get table relationships (for multi-table queries)
@app.get("/api/relationships")
async def get_relationships():
    """Returns the relationships between tables for multi-table joins"""
    relationships = {
        "complaints": {
            "primary_key": "complRegNum",
            "foreign_keys": [
                {"column": "districtMasterId", "references": {"table": "districts", "column": "districtMasterId"}},
                {"column": "officeMasterId", "references": {"table": "offices", "column": "officeMasterId"}},
                {"column": "policeStationMasterId", "references": {"table": "police-stations", "column": "policeStationMasterId"}}
            ]
        },
        "districts": {
            "primary_key": "districtMasterId",
            "columns": ["districtMasterId", "districtName"]
        },
        "offices": {
            "primary_key": "officeMasterId",
            "columns": ["officeMasterId", "officeName"]
        },
        "police-stations": {
            "primary_key": "policeStationMasterId",
            "columns": ["policeStationMasterId", "addressPs"]
        },
        "join_examples": {
            "complaints_with_district_names": """
SELECT c."complRegNum", c."complRegDt", d."districtName", c."complDesc", c."statusOfComplaint"
FROM complaints c
JOIN districts d ON c."districtMasterId" = d."districtMasterId"
LIMIT 10""",
            "complaints_with_office_names": """
SELECT c."complRegNum", c."complRegDt", o."officeName", c."complDesc", c."statusOfComplaint"
FROM complaints c
JOIN offices o ON c."officeMasterId" = o."officeMasterId"
LIMIT 10""",
            "complaints_with_police_station_names": """
SELECT c."complRegNum", c."complRegDt", ps."addressPs" as police_station, c."complDesc", c."statusOfComplaint"
FROM complaints c
JOIN "police-stations" ps ON c."policeStationMasterId" = ps."policeStationMasterId"
LIMIT 10""",
            "full_join_all_tables": """
SELECT c."complRegNum", c."complRegDt", 
       d."districtName" as district, 
       o."officeName" as office, 
       ps."addressPs" as police_station,
       c."complDesc", c."statusOfComplaint"
FROM complaints c
JOIN districts d ON c."districtMasterId" = d."districtMasterId"
JOIN offices o ON c."officeMasterId" = o."officeMasterId"
JOIN "police-stations" ps ON c."policeStationMasterId" = ps."policeStationMasterId"
LIMIT 10"""
        }
    }
    return relationships

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)