"""Reset repository statistics"""
import json
from datetime import datetime

# Read scheduled tasks
with open('data/scheduled_tasks.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Reset testsite statistics
key = 'scheduled-oxygen922-testsite'
if key in data:
    data[key]['execution_count'] = 0
    data[key]['total_articles_collected'] = 0
    data[key]['last_execution'] = None
    data[key]['created_at'] = datetime.now().isoformat()
    data[key]['updated_at'] = datetime.now().isoformat()
    print(f'OK: Reset {key}')
    print(f'  execution_count: 0')
    print(f'  total_articles_collected: 0')
    print(f'  last_execution: None')

# Save
with open('data/scheduled_tasks.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print('\nDone! Refresh the page to see updated stats.')
