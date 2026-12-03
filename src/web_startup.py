"""Check that the selected web workspace has active accounts with passwords."""
from src.authorization import load_users
from src.config import workspace_path
from src.credentials import credential_path


def validate_web_workspace():
    root = workspace_path('.').resolve()
    if not root.is_dir():
        raise ValueError('The selected workspace folder does not exist.')
    try:
        users, rejected = load_users(path=root / 'data/users.json')
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        raise ValueError('The selected workspace has missing or invalid user records.') from error
    if rejected or not users:
        raise ValueError('The selected workspace needs valid, active user records.')
    ready = sum(credential_path(uid, directory=root / 'keys/passwords').is_file()
                for uid in users)
    if not ready:
        raise ValueError(
            'No active accounts in this workspace have saved passwords. '
            'Select the workspace where you created your accounts, or run '
            'src.setup_password for an active user in a new workspace.'
        )
    return {'workspace': str(root), 'active_users': len(users), 'password_accounts': ready}
