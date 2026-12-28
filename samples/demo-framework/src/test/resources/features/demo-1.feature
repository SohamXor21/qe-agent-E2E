@DEMO-1
Feature: User can log in to Sample Shop and see the product list

  Scenario: Successful login shows products
    Given the user opens the "Login" page
    When the user logs in as "standard_user" with password "secret_sauce"
    Then the "Products" page is displayed
    And at least 1 product card is visible

  Scenario: Invalid password shows an error
    Given the user opens the "Login" page
    When the user logs in as "standard_user" with password "wrong_password"
    Then the error message "Invalid username or password" is shown

  Scenario: Empty username is rejected
    Given the user opens the "Login" page
    When the user clicks "Login"
    Then the error message "Username is required" is shown
