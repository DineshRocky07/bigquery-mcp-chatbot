def get_table_info(table_name):
    return {
        "table_name": table_name,
        "columns": ["id", "name", "department"]
    }



tools =[
    {
        "type": "function",
        "function": {
            "name": "get_table_info",
            "description": "Get column information for a table",
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Name of the table"
                    }
                },
                "required": ["table_name"]
            }
        }
    }
    
]