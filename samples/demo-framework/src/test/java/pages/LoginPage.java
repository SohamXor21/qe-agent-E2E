package pages;

import com.microsoft.playwright.Locator;
import com.microsoft.playwright.Page;

public class LoginPage {
    private final Page page;
    public LoginPage(Page page) { this.page = page; }
    public Locator username() { return page.getByTestId("username"); }
    public Locator password() { return page.getByTestId("password"); }
}
