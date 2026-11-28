from chat.rag import search_guidelines

def test_flood_ro():
    assert search_guidelines('Ce fac la inundație?')[0]['id'] == 'FLOOD'

def test_fire_en():
    assert search_guidelines('Wildfire approaching')[0]['id'] == 'FIRE'

def test_unknown():
    assert search_guidelines('quantum mechanics') == []
