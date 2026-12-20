import sqlite3
import sys

import pytest

sys.path.append('./')

from lib.profile_manager import ProfileManager


@pytest.fixture
def pm(tmp_path):
    return ProfileManager(db_path=str(tmp_path / 'profiles.db'), songs_dir=str(tmp_path / 'Songs'))


def test_constants_match_plan():
    assert ProfileManager.THEMES == ('noche', 'oceano', 'bosque', 'atardecer', 'caramelo', 'clasico')
    assert len(ProfileManager.AVATARS) == 20
    assert ProfileManager.AVATARS[0] == 'gato-piano'
    assert ProfileManager.AVATARS[-1] == 'cohete-notas'


def test_create_assigns_unused_theme_and_avatar(pm):
    a = pm.create_profile('Ana')
    b = pm.create_profile('Beto')
    assert pm.get_prefs(a) == {'theme': 'noche', 'avatar': 'gato-piano'}
    assert pm.get_prefs(b) == {'theme': 'oceano', 'avatar': 'perro-trompeta'}


def test_create_wraps_to_first_when_all_used(pm):
    for i in range(20):
        pm.create_profile(f'u{i}')
    last = pm.create_profile('last')
    assert pm.get_prefs(last) == {'theme': 'noche', 'avatar': 'gato-piano'}


def test_create_profile_validates_name(pm):
    pm.create_profile('Toni')
    for bad in ('', '   ', 'x' * 21, 'toni'):
        with pytest.raises(ValueError):
            pm.create_profile(bad)


def test_validate_name_messages(pm):
    pm.create_profile('Toni')
    with pytest.raises(ValueError, match='empty'):
        pm.validate_name('  ')
    with pytest.raises(ValueError, match='too_long'):
        pm.validate_name('x' * 21)
    with pytest.raises(ValueError, match='duplicate'):
        pm.validate_name('TONI')
    assert pm.validate_name('  ' + 'x' * 20 + '  ') == 'x' * 20


def test_rename_profile(pm):
    a = pm.create_profile('Ana')
    pm.create_profile('Beto')
    pm.rename_profile(a, 'ANA')  # own name, different case: allowed
    assert pm.get_profiles()[0]['name'] == 'ANA'
    with pytest.raises(ValueError, match='duplicate'):
        pm.rename_profile(a, 'beto')
    with pytest.raises(ValueError, match='empty'):
        pm.rename_profile(a, ' ')
    with pytest.raises(ValueError):
        pm.rename_profile(999, 'Zoe')


def test_get_profiles_with_prefs_sorted_by_name(pm):
    pm.create_profile('beto')
    pm.create_profile('Ana')
    rows = pm.get_profiles_with_prefs()
    assert [r['name'] for r in rows] == ['Ana', 'beto']
    assert set(rows[0]) == {'id', 'name', 'theme', 'avatar'}


def test_set_prefs_and_rejects_unknown(pm):
    a = pm.create_profile('Ana')
    pm.set_prefs(a, theme='bosque')
    assert pm.get_prefs(a) == {'theme': 'bosque', 'avatar': 'gato-piano'}
    pm.set_prefs(a, avatar='teclado')
    assert pm.get_prefs(a) == {'theme': 'bosque', 'avatar': 'teclado'}
    with pytest.raises(ValueError):
        pm.set_prefs(a, theme='nope')
    with pytest.raises(ValueError):
        pm.set_prefs(a, avatar='nope')
    with pytest.raises(ValueError):
        pm.set_prefs(999, theme='noche')
    assert pm.get_prefs(a) == {'theme': 'bosque', 'avatar': 'teclado'}
    assert pm.get_prefs(999) is None


def test_set_prefs_invalid_avatar_does_not_apply_theme(pm):
    a = pm.create_profile('Ana')
    with pytest.raises(ValueError):
        pm.set_prefs(a, theme='bosque', avatar='nope')
    assert pm.get_prefs(a)['theme'] == 'noche'


def test_favorites_toggle_and_isolated_per_profile(pm):
    a = pm.create_profile('Ana')
    b = pm.create_profile('Beto')
    pm.set_favorite(a, ' song.mid ', True)
    pm.set_favorite(a, 'song.mid', True)  # idempotent
    pm.set_favorite(a, 'other.mid', True)
    assert sorted(pm.get_favorites(a)) == ['other.mid', 'song.mid']
    assert pm.get_favorites(b) == []
    pm.set_favorite(a, 'song.mid', False)
    assert pm.get_favorites(a) == ['other.mid']
    pm.set_favorite(a, 'missing.mid', False)  # no error
    with pytest.raises(ValueError):
        pm.set_favorite(a, '  ', True)


def test_delete_cascades_prefs_and_favorites(pm):
    a = pm.create_profile('Ana')
    pm.set_favorite(a, 'song.mid', True)
    pm.delete_profile(a)
    with sqlite3.connect(pm.db_path) as conn:
        assert conn.execute('SELECT COUNT(*) FROM profile_prefs').fetchone()[0] == 0
        assert conn.execute('SELECT COUNT(*) FROM favorites').fetchone()[0] == 0


def test_existing_db_migrates(tmp_path):
    db = tmp_path / 'profiles.db'
    conn = sqlite3.connect(str(db))
    conn.execute('CREATE TABLE profiles (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE)')
    conn.execute("INSERT INTO profiles(name) VALUES('Ana')")
    conn.execute("INSERT INTO profiles(name) VALUES('Beto')")
    conn.commit()
    conn.close()
    pm = ProfileManager(db_path=str(db), songs_dir=str(tmp_path / 'Songs'))
    ana, beto = pm.get_profile_id('Ana'), pm.get_profile_id('Beto')
    assert pm.get_prefs(ana) == {'theme': 'noche', 'avatar': 'gato-piano'}
    assert pm.get_prefs(beto) == {'theme': 'oceano', 'avatar': 'perro-trompeta'}
    pm.set_favorite(ana, 'x.mid', True)
    assert pm.get_favorites(ana) == ['x.mid']
    # re-opening does not reassign
    pm.set_prefs(ana, theme='clasico')
    pm2 = ProfileManager(db_path=str(db), songs_dir=str(tmp_path / 'Songs'))
    assert pm2.get_prefs(ana)['theme'] == 'clasico'
