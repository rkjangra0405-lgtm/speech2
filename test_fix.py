from sqlalchemy import create_engine, text

engine = create_engine('postgresql://postgres:Ravi%401234@localhost:5432/speech2_db')

with engine.connect() as conn:
    # Test the COALESCE fix
    sql = '''SELECT COALESCE(NULLIF(TRIM("districtName"), ''), 'Unknown District') as districtName, COUNT(*) as count 
             FROM complaints 
             GROUP BY "districtName" 
             ORDER BY count DESC 
             LIMIT 10'''
    
    result = conn.execute(text(sql))
    print("District counts (with 'Unknown District' for NULL/empty):")
    for row in result:
        print(f"  {row[0]!r}: {row[1]} records")
    
    # Test a sample query that shows complaints with district names
    sql2 = '''SELECT "complRegNum", "complRegDt", 
                     COALESCE(NULLIF(TRIM("districtName"), ''), 'Unknown District') as districtName, 
                     "complDesc", "statusOfComplaint" 
              FROM complaints 
              ORDER BY "complRegDt" DESC 
              LIMIT 5'''
    
    print("\nSample complaints with fixed district names:")
    result2 = conn.execute(text(sql2))
    for row in result2:
        print(f"  RegNum: {row[0]}, District: {row[2]!r}, Status: {row[4]}")