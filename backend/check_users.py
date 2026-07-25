from models.database import SessionLocal, User, FacultyProfile, StudentProfile

def list_users():
    db = SessionLocal()
    users = db.query(User).all()
    with open("hod_info.txt", "w", encoding="utf-8") as f:
        f.write(f"{'Username':<15} | {'Role':<10} | {'Name':<20} | {'Designation/Dept'}\n")
        f.write("-" * 70 + "\n")
        
        for user in users:
            extra_info = ""
            if user.role == "faculty":
                profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == user.id).first()
                if profile:
                    extra_info = f"{profile.designation} ({profile.department})"
            elif user.role == "student":
                profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
                if profile:
                    extra_info = f"{profile.department} (Sem {profile.semester})"
                    
            f.write(f"{user.username:<15} | {user.role:<10} | {user.full_name:<20} | {extra_info}\n")
            
    print("User list written to hod_info.txt")
        
    db.close()

if __name__ == "__main__":
    list_users()
