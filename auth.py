"""
auth.py - Week 9: register and log in from the terminal.

Passwords are hashed with bcrypt. Users are kept in DATA/users.txt, one per line: username,hash

Run it:  python auth.py
"""

from pathlib import Path  # to build the path to users.txt that works on any computer
import bcrypt  # for hashing and checking passwords safely

# Path to the file where users are saved: same folder as this file / DATA / users.txt
USERS_FILE = Path(__file__).parent / "DATA" / "users.txt"

def generate_hash(password):#comments are the steps involved
    """Turn a password into a bcrypt hash (returned as text)."""
    # 1. bcrypt only works with bytes, so turn the password into bytes
    byte_password = password.encode("utf-8")
    # 2. Make a new random salt that gives a different hash every time to the same password
    salt = bcrypt.gensalt()
    # 3. Hash password + salt together
    hashed = bcrypt.hashpw(byte_password, salt)
    # 4. Turn the hash back to text so we can save it in users.txt
    return hashed.decode("utf-8")

def is_valid_hash(password, hashed):
    """True if the password matches the stored hash."""
    #  typed password into bytes
    byte_password = password.encode("utf-8")
    # stored hash from the file into bytes
    byte_hashed = hashed.encode("utf-8")
    # checkpw pulls the salt out of the stored hash and then re-hashes the typed
    #    password with that same salt, and returns True/False if they match.
    
    return bcrypt.checkpw(byte_password, byte_hashed)#     == not used here because the salt is different each time

def user_exists(username, path=USERS_FILE):
    """True if this username is already in the file."""
    
    if not path.exists():# If the file doesn't exist yet then no users exist
        return False
    
    with open(path, "r") as file:# Goes through the file line by line
        for line in file:
            # Split each line into username and hash at the first comma
            stored_name, _ = line.strip().split(",", 1)
            # Compare without caring about capital letters, i.e "Rue" == "rue"
            if stored_name.lower() == username.lower():
                return True
    return False

def register_user(username, password, path=USERS_FILE):
    """Add a new user. Returns (True or False, a message)."""
    # Clean up whitespaces at the start and end of the username
    username = username.strip()
    # Username can't be empty, and can't have a comma because comma separates username and hash
    if username == "" or "," in username:
        return False, "Username cannot be empty or contain a comma."
    # Password rule is: at least 8 characters
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    # this Does not allow two accounts with the same username
    if user_exists(username, path):
        return False, "That username is already taken."

    # Makes the DATA folder if it doesn't exist yet, otherwise writing to a new file would crash
    path.parent.mkdir(exist_ok=True)
    # Add the new user at the end of the file as username,hash
    with open(path, "a") as file:
        file.write(f"{username},{generate_hash(password)}\n")
    return True, "Registered. You can log in now."

def login_user(username, password, path=USERS_FILE):
    """Check a username and password. Returns (True or False, a message)."""
    # Only check if the file exists
    if path.exists():
        with open(path, "r") as file:
            for line in file:
                # Split the line into the saved username and saved hash
                stored_name, stored_hash = line.strip().split(",", 1)
                # Find the matching username, ignoring capitals and spaces
                if stored_name.lower() == username.strip().lower():
                    # Found the user, now checks if the password matches the hash
                    if is_valid_hash(password, stored_hash):
                        return True, "Welcome back!"
                    break
    # Same message for wrong username or wrong password on purpose,
    # so someone can't tell which one was wrong
    return False, "Wrong username or password."

def main():
    """A small menu to try it out."""
    while True:
        print("\n1. Register\n2. Log in\n3. Exit")
        choice = input("> ")
        if choice == "3":
            print("Goodbye!")
            break
        if choice in ("1", "2"):
            name = input("Username: ")
            password = input("Password: ")
            if choice == "1":
                ok, message = register_user(name, password)
            else:
                ok, message = login_user(name, password)
            print(("OK: " if ok else "NO: ") + message)

if __name__ == "__main__":
    #runs main() only from auth.py directly...not when imported
    main()