import os
import csv
import re
import warnings
import pdfplumber
from dotenv import load_dotenv
from time import sleep
from selenium import webdriver
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import ElementNotInteractableException
import logging
logging.getLogger("pdfminer").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")


load_dotenv()


#  Open PowerShell and execute the command given below
# Stop-Process -Name msedge -Force

class Bot:
    def __init__(self):
        self.driver = None
        self.login()    


    # New extract_data_from_pdf method
    @staticmethod
    def extract_data_from_pdf(file_path):

        emails = set()
        skipped = []

        email_pattern = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)

        domain_fixes = {
            ".c": ".com",
            ".co": ".com",
            ".comn": ".com",
            ".cpm": ".com",
            ".con": ".com",
            ".comm": ".com",

            "@gmil.com": "@gmail.com",
            "@gmal.com": "@gmail.com",
            "@gamil.com": "@gmail.com",
            "@gmail.co": "@gmail.com",
            "@gmail.con": "@gmail.com",
            "@gmail.cm": "@gmail.com",
            "@gmaill.com": "@gmail.com",

            "@yaho.com": "@yahoo.com",
            "@yaoo.com": "@yahoo.com",
            "@yhoo.com": "@yahoo.com",
            "@yahoo.co": "@yahoo.com",
            "@yahoo.cm": "@yahoo.com",

            "@hotmal.com": "@hotmail.com",
            "@hotmial.com": "@hotmail.com",
            "@hotmil.com": "@hotmail.com",
            "@homtail.com": "@hotmail.com",
            "@hotmail.co": "@hotmail.com",

            "@outlok.com": "@outlook.com",
            "@outllok.com": "@outlook.com",
            "@outloo.com": "@outlook.com",
            "@outlook.co": "@outlook.com",

            "@redif.com": "@rediff.com",
            "@rediffmai.com": "@rediffmail.com",
            "@redifmail.com": "@rediffmail.com",

            ".cim": ".com",
            ".clm": ".com",
            ".vom": ".com",
            ".xom": ".com",
        }

        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                found = email_pattern.findall(text)

                for email in found:
                    email = email.strip()

                    # Apply domain fixes
                    for wrong, right in domain_fixes.items():
                        if email.endswith(wrong):
                            email = email.replace(wrong, right)

                    # Validate again
                    if email_pattern.match(email):
                        emails.add(email)
                    else:
                        skipped.append(email)

                # Extract tables if any exist
                tables = page.extract_tables()
                for table in tables or []:
                    for row in table:
                        for cell in row:
                            if not cell:
                                continue
                            found = email_pattern.findall(cell)
                            for email in found:
                                email = email.strip()
                                for wrong, right in domain_fixes.items():
                                    if email.endswith(wrong):
                                        email = email.replace(wrong, right)

                                if email_pattern.match(email):
                                    emails.add(email)
                                else:
                                    skipped.append(email)

        final_list = [{"Email": e.lower().strip()} for e in emails]

        # print(f"✅ Extracted {len(final_list)} valid emails | ❌ Skipped {len(skipped)} invalid entries")       #for testing purpose
        return final_list



    # New load_sent_method
    @staticmethod
    def load_sent_emails(log_path= os.getenv("Sent_log")):          #Sent log file will be csv file
        sent_emails = set()
        try:
            with open(log_path, mode='r', newline='', encoding='utf-8') as file:
                reader = csv.DictReader(file)

                # Find the correct email column dynamically
                email_column = None
                for col in reader.fieldnames:
                    if col.strip().lower() == "email":
                        email_column = col
                        break

                if not email_column:
                    # print("⚠️ No 'Email' column found in sent_log.csv")                    #for testing purpose
                    return sent_emails

                for row in reader:
                    email = row.get(email_column, "").strip()
                    if email:
                        sent_emails.add(email)

        except FileNotFoundError:
            # First run → no file yet
            pass

        return sent_emails


    @staticmethod
    def append_to_log(sent_entries, log_path= os.getenv("Sent_log")):    #Sent log file will be csv file
        file_exists = os.path.exists(log_path)   
        with open(log_path, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=['Email', 'Name', 'Title', 'Company'])
            if not file_exists:
                writer.writeheader()
            for entry in sent_entries:
                # Ensure missing fields do not break export
                entry.setdefault("Name", "")
                entry.setdefault("Title", "")
                entry.setdefault("Company", "")
                writer.writerow(entry)

    def setup_browser(self):

        # For EDGE_DRIVER_PATH-> # Download the Microsoft Edge WebDriver that matches your Edge browser version, extract it and copy the extracted file to your project folder and paste it, and now copy the full path of msedgedriver.exe pasted file in your project folder  (e.g., C:\WebDrivers\edgedriver_win64\msedgedriver.exe). Use this path as your EDGE_DRIVER_PATH in the .env file  .
        edge_driver_path = os.getenv("EDGE_DRIVER_PATH")        


        # For USER_DATA_DIR-> # Open File Explorer and paste    %LOCALAPPDATA%\Microsoft\Edge\User    Data into the address bar to access your Edge browser profiles. Copy this directory path and set it as USER_DATA_DIR in your .env file.
        user_data_dir = os.getenv("USER_DATA_DIR")              #
        profile = "Default"

        options = Options()
        options.add_argument(f"--user-data-dir={user_data_dir}")
        options.add_argument(f"--profile-directory={profile}")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)

        service = Service(executable_path=edge_driver_path)
        self.driver = webdriver.Edge(service=service, options=options)
        print("Browser Setup Successfully")

    def send_email(self, person):
        wait = WebDriverWait(self.driver, 30)
        self.driver.get('https://mail.google.com/mail/u/0/#inbox')

        # print(f"Preparing email for: {person['Email']}")               #for testing purpose
        sleep(3)

        compose_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//div[@role='button' and contains(text(),'Compose')]")))
        compose_button.click()

        to_field = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@aria-label='To recipients']")))
        try:
            to_field.click()
            sleep(3)
            to_field.send_keys(person['Email'])
        except ElementNotInteractableException:
            self.driver.execute_script("arguments[0].value = arguments[1];", to_field, person['Email'])

        sleep(4)

        subject_field = self.driver.find_element(By.NAME, "subjectbox")
        subject_field.send_keys(os.getenv("EMAIL_SUBJECT"))             # put the subject line of email

        message_body = wait.until(EC.presence_of_element_located((By.XPATH, "//div[@aria-label='Message Body']")))
        message_body.send_keys("EMAIL_BODY")            # put the email body here
        

        

        file_input = self.driver.find_element(By.XPATH, "//input[@type='file']")
        file_input.send_keys(os.getenv("RESUME_PATH"))              # put the resume in this project folder and paste its path here
        sleep(4)

        send_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//div[@role='button' and contains(@aria-label,'Send')]")))
        send_button.click()

        # print(f"Email sent to: {person['Email']}")                 #for testing purpose
        sleep(5)



    
    def login(self):
        print("Script Started")
        load_all_data = self.extract_data_from_pdf(os.getenv("HR_Emails"))          # HR pdf file path/name also put that file in this project folder
        all_data = list({d['Email']: d for d in load_all_data}.values())

        sent_emails = self.load_sent_emails()
        # print("sent_emails is: ", sent_emails)                 #for testing purpose

        # Filter unsent and take first 10
        unsent_data = [entry for entry in all_data if entry['Email'].strip().lower() not in sent_emails][:10]

        # print("Unsent_data is: " , unsent_data)                #for testing purpose

        if not unsent_data:
            # print("No new emails to send.")                    #for testing purpose
            return
        
        self.setup_browser()
        sleep(5)
        successfully_sent = []
        failed_sent = []

#  unsent data = [{1},{2},{3},{4},{5}]

        for person in unsent_data:
            try:
                self.send_email(person)
                successfully_sent.append(person)
                # print(f"✅ Email sent to: {person['Email']}")              #for testing purpose
            except Exception as e:
                # print(f"Error sending to {person['Email']}: {e}")          #for testing purpose
                failed_sent.append(person)
                continue

        # Log only successful emails to sent_log
        if successfully_sent:
            self.append_to_log(successfully_sent, log_path=os.getenv("Sent_log"))       #Sent log file will be csv file
            # print(f"{len(successfully_sent)} emails logged as sent.")                 #for testing purpose

        # Log failed emails separately
        if failed_sent:
            self.append_to_log(failed_sent, log_path=os.getenv("Failed_log"))    #Failed log file will be csv file 
            # print(f"{len(failed_sent)} emails logged as failed.")              #for testing purpose

        print("Emails sent and log updated.")
        print("End of Program")
        sleep(10)
        self.driver.quit()

def main():
    my_bot = Bot()


if __name__ == '__main__':
    main()





# 10 nov 2025 end of program successfull runned first time


