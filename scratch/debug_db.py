from sqlalchemy import create_engine, text

engine = create_engine('postgresql://postgres:Ravi%401234@localhost:5432/speech2_db')

with engine.connect() as conn:
    print("Complaints in JIND using new robust logic:")
    sql = '''SELECT COUNT(*) 
             FROM complaints c
             LEFT JOIN districts d ON COALESCE(c."transferDistrictCd", c."districtMasterId") = d."districtMasterId"
             WHERE d."districtName" ILIKE '%jind%' 
                OR c."addressDistrict" ILIKE '%jind%' 
                OR c."districtName" ILIKE '%jind%\''''
    res = conn.execute(text(sql))
    print("  -", res.fetchone()[0])
