#define _WIN32_WINNT 0x0A00 
#define WINVER 0x0A00

#include <iostream>
#include <string>
#include <conio.h>
#include <iomanip>
#include <vector>
#include <algorithm> // For transform/remove
#include <fstream>   // For file writing
#include "httplib.h" 
#include "Dependencies/include/nlohmann/json.hpp" 

using json = nlohmann::json;
using namespace std;

httplib::Client cli("localhost", 5000);
int current_user_id = -1;
string current_role = "";
string current_username = "";

// --- Layout Constants ---
const int COL_TITLE = 60; // Wide column for movie titles
const int COL_SCORE = 10;
const int COL_DATE  = 12;
const int COL_USER  = 15;
const int COL_ID    = 5;
const int COL_ROLE  = 10;

// --- Alignment Helpers ---

string sanitize(string str) {
    string res = "";
    for (char c : str) {
        if (isprint(c)) res += c;
    }
    return res;
}

string fit_str(string str, size_t width) {
    str = sanitize(str);
    if (str.length() > width) {
        return str.substr(0, width - 3) + "...";
    }
    return str;
}

void printRow(const vector<string>& data, const vector<int>& widths) {
    cout << "|";
    for (size_t i = 0; i < data.size(); i++) {
        cout << " " << left << setw(widths[i]) << fit_str(data[i], widths[i]) << " |";
    }
    cout << "\n";
}

void printDivider(const vector<int>& widths) {
    cout << "+";
    for (int w : widths) {
        cout << string(w + 2, '-') << "+";
    }
    cout << "\n";
}

// --- Utils ---

string url_encode(string str) {
    string encoded = "";
    for (char c : str) {
        if (c == ' ') encoded += "%20";
        else encoded += c;
    }
    return encoded;
}

string getPassword() {
    string password;
    char ch;
    while (true) {
        ch = _getch(); 
        if (ch == 13) { cout << endl; break; }
        else if (ch == 8) {
            if (!password.empty()) {
                password.pop_back();
                cout << "\b \b";
            }
        }
        else {
            password.push_back(ch);
            cout << '*';
        }
    }
    return password;
}

// --- Auth Functions ---

void registerUser() {
    string name, username, password;
    cout << "\n=== REGISTER NEW USER ===\n";
    cout << "Enter Name: "; getline(cin, name);
    cout << "Enter Username: "; getline(cin, username);
    cout << "Enter Password: "; password = getPassword();

    json payload = {{"name", name}, {"username", username}, {"password", password}};
    auto res = cli.Post("/register", payload.dump(), "application/json");
    if (res && res->status == 201) cout << "✅ Registration Successful! Please Login.\n";
    else cout << "❌ Registration Failed. Username might be taken.\n";
}

bool loginUser() {
    string username, password;
    cout << "\n=== LOGIN ===\n";
    cout << "Username: "; getline(cin, username);
    cout << "Password: "; password = getPassword();

    json payload = {{"username", username}, {"password", password}};
    auto res = cli.Post("/login", payload.dump(), "application/json");

    if (res && res->status == 200) {
        auto data = json::parse(res->body);
        current_user_id = data["id"];
        current_role = data["role"];
        current_username = data["name"];
        cout << "✅ Welcome, " << current_username << " (" << current_role << ")\n";
        return true;
    }
    cout << "❌ Login Failed! Invalid credentials.\n";
    return false;
}

void changePassword() {
    string old_pass, new_pass;
    cout << "\n=== CHANGE PASSWORD ===\n";
    cout << "Enter Old Password: "; old_pass = getPassword();
    cout << "Enter New Password: "; new_pass = getPassword();
    
    json payload = {{"user_id", current_user_id}, {"old_password", old_pass}, {"new_password", new_pass}};
    auto res = cli.Post("/change_password", payload.dump(), "application/json");
    
    if (res && res->status == 200) cout << "✅ Password changed successfully!\n";
    else cout << "❌ Error: Incorrect old password.\n";
}

// --- User Features ---

void getRecommendations() {
    string movie_name;
    cout << "\n>> Enter movie name: ";
    getline(cin, movie_name);

    string url = "/recommend?movie=" + url_encode(movie_name) + "&user_id=" + to_string(current_user_id);
    auto res = cli.Get(url.c_str());

    if (res && res->status == 200) {
        try {
            auto result = json::parse(res->body);
            cout << "\nResults for: " << result["searched_movie"].get<string>() << "\n";

            if (result.contains("accuracies")) {
                cout << "Model Accuracies:\n";
                for (auto& el : result["accuracies"].items()) {
                    cout << " - " << left << setw(25) << el.key() << ": " << el.value().get<string>() << "\n";
                }
            }

            auto all_recs = result["recommendations"];
            string model_keys[3] = {"Model 1 (Cosine Similarity)", "Model 2 (TF-IDF)", "Model 3 (KNN)"};
            
            // Uses global constant COL_TITLE (60)
            vector<string> headers = {"Movie Title", "Score"};
            vector<int> widths = {COL_TITLE, COL_SCORE};

            for (const string& key : model_keys) {
                if (all_recs.contains(key)) {
                    cout << "\n>>> " << key << "\n";
                    printDivider(widths);
                    printRow(headers, widths);
                    printDivider(widths);
                    
                    for (const auto& item : all_recs[key]) {
                        string title = item["title"].get<string>();
                        string score = to_string(item["score"].get<double>()); 
                        score = score.substr(0, score.find(".") + 5); 

                        printRow({title, score}, widths);
                    }
                    printDivider(widths);
                }
            }
            cout << "\n";
        } catch (json::parse_error& e) { cout << "JSON Error: " << e.what() << "\n"; }
    } else {
        cout << "❌ Movie not found.\n";
    }
}

void getUserHistory() {
    string url = "/history?user_id=" + to_string(current_user_id);
    cout << "\n1. View All\n2. Filter by Date\nChoice: ";
    string choice; getline(cin, choice);
    if (choice == "2") {
        string date; cout << "Enter Date: "; getline(cin, date);
        url += "&date=" + date;
    }

    auto res = cli.Get(url.c_str());
    if (res && res->status == 200) {
        auto history = json::parse(res->body);
        cout << "\n=== YOUR SEARCH HISTORY ===\n";
        
        vector<string> headers = {"Date", "Movie Searched"};
        vector<int> widths = {COL_DATE, COL_TITLE};

        printDivider(widths);
        printRow(headers, widths);
        printDivider(widths);

        if (history.empty()) {
            printRow({"No records found", ""}, widths);
        } else {
            for (const auto& item : history) {
                string dateStr = item["date"].get<string>().substr(0, 10);
                string movieStr = item["movie"].get<string>();
                printRow({dateStr, movieStr}, widths);
            }
        }
        printDivider(widths);
    }
}

// --- Admin Features ---

void adminGetStats() {
    auto res = cli.Get("/admin/stats");
    if (res && res->status == 200) {
        try {
            auto stats = json::parse(res->body);
            cout << "\n=== SYSTEM STATISTICS ===\n";
            
            vector<string> headers = {"Metric", "Value"};
            // UPDATED: Increased second column width to 60 to prevent truncation
            vector<int> widths = {30, 60}; 

            printDivider(widths);
            printRow(headers, widths);
            printDivider(widths);

            printRow({"Total Users", to_string(stats["total_users"].get<int>())}, widths);
            printRow({"Total Searches", to_string(stats["total_searches"].get<int>())}, widths);
            printRow({"Top Movie", stats["top_movie"].get<string>()}, widths);
            
            printDivider(widths);

        } catch (json::parse_error& e) { cout << "JSON Error.\n"; }
    } else { cout << "❌ Failed to fetch stats.\n"; }
}

void adminViewAllHistory() {
    string url = "/history?admin_view=true";
    cout << "\n1. View All\n2. Filter by Date\n3. Between Dates\n4. By UserID\n5. By Username\nChoice: ";
    string choice; getline(cin, choice);

    if (choice == "2") {
        string date; cout << "Date (YYYY-MM-DD): "; getline(cin, date); url += "&date=" + date;
    } else if (choice == "3") {
        string s, e; cout << "Start: "; getline(cin, s); cout << "End: "; getline(cin, e); url += "&start_date=" + s + "&end_date=" + e;
    } else if (choice == "4") {
        string id; cout << "User ID: "; getline(cin, id); url += "&target_user_id=" + id;
    } else if (choice == "5") {
        string u; cout << "Username: "; getline(cin, u); url += "&target_username=" + url_encode(u);
    }

    auto res = cli.Get(url.c_str());
    if (res && res->status == 200) {
        auto history = json::parse(res->body);
        cout << "\n=== GLOBAL SEARCH RESULTS ===\n";
        
        vector<string> headers = {"Date", "User", "Movie"};
        vector<int> widths = {COL_DATE, COL_USER, COL_TITLE};

        printDivider(widths);
        printRow(headers, widths);
        printDivider(widths);
        
        if (history.empty()) {
            printRow({"No Data", "-", "-"}, widths);
        } else {
            for (const auto& item : history) {
                printRow({
                    item["date"].get<string>().substr(0, 10),
                    item["username"].get<string>(),
                    item["movie"].get<string>()
                }, widths);
            }
        }
        printDivider(widths);
    }
}

void adminExportHistory() {
    string filename = "C:\\Users\\Akas4\\OneDrive\\Desktop\\Projekt\\search_history.csv";
    cout << "\n...Downloading history to '" << filename << "'...\n";

    auto res = cli.Get("/admin/export_history");

    if (res && res->status == 200) {
        ofstream file(filename);
        if (file.is_open()) {
            file << res->body;
            file.close();
            cout << "✅ Export Complete. File saved to: " << filename << "\n";
        } else {
            cout << "❌ Error: Could not write to file. Check if the directory exists.\n";
        }
    } else {
        cout << "❌ Export failed. Server status: " << (res ? to_string(res->status) : "No Response") << "\n";
    }
}

void adminDeleteUser() {
    auto res = cli.Get("/admin/users");
    if (res && res->status == 200) {
        auto users = json::parse(res->body);
        cout << "\n=== REGISTERED USERS ===\n";
        
        vector<string> headers = {"ID", "Username", "Role"};
        vector<int> widths = {COL_ID, COL_USER, COL_ROLE};

        printDivider(widths);
        printRow(headers, widths);
        printDivider(widths);
        
        for (const auto& user : users) {
            printRow({
                to_string(user["id"].get<int>()),
                user["username"].get<string>(),
                user["role"].get<string>()
            }, widths);
        }
        printDivider(widths);

        string id_to_del;
        cout << "\nEnter User ID to DELETE (0 to cancel): "; getline(cin, id_to_del);
        
        if (id_to_del != "0" && id_to_del != to_string(current_user_id)) {
            string url = "/admin/users?user_id=" + id_to_del;
            auto delRes = cli.Delete(url.c_str());
            if (delRes && delRes->status == 200) cout << "✅ User Deleted.\n";
            else cout << "❌ Error deleting user.\n";
        } else if (id_to_del == to_string(current_user_id)) {
            cout << "❌ You cannot delete yourself.\n";
        }
    }
}

// --- Menus ---

void userMenu() {
    while (true) {
        cout << "\n--- USER MENU ---\n";
        cout << "1. Get Recommendation\n2. Search History\n3. Change Password\n4. Logout\nChoice: ";
        string choice; getline(cin, choice);
        if (choice == "1") getRecommendations();
        else if (choice == "2") getUserHistory();
        else if (choice == "3") changePassword();
        else if (choice == "4") break;
        else cout << "Invalid choice.\n";
    }
}

void adminMenu() {
    while (true) {
        cout << "\n--- ADMIN MENU ---\n";
        cout << "1. Get Recommendation\n2. Global History\n3. System Stats\n4. Delete User\n5. Export History (CSV)\n6. Logout\nChoice: ";
        string choice; getline(cin, choice);
        if (choice == "1") getRecommendations();
        else if (choice == "2") adminViewAllHistory();
        else if (choice == "3") adminGetStats();
        else if (choice == "4") adminDeleteUser();
        else if (choice == "5") adminExportHistory();
        else if (choice == "6") break;
        else cout << "Invalid choice.\n";
    }
}

int main() {
    while (true) {
        cout << "\n" << string(40, '=') << "\n";
        cout << "  MOVIE SYSTEM LOGIN  \n";
        cout << string(40, '=') << "\n";
        cout << "1. Login\n2. Register New User\n3. Exit\nChoice: ";
        string choice; getline(cin, choice);
        if (choice == "1") {
            if (loginUser()) {
                if (current_role == "admin") adminMenu();
                else userMenu();
                current_user_id = -1; current_role = "";
            }
        } 
        else if (choice == "2") registerUser(); 
        else if (choice == "3") break;
    }
    return 0;
}