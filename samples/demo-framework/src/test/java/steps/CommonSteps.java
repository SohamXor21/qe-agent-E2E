package steps;

import io.cucumber.java.en.Given;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.When;

public class CommonSteps {

    @Given("the user opens the {string} page")
    public void openPage(String page) { }

    @When("the user clicks {string}")
    public void click(String label) { }

    @Then("the error message {string} is shown")
    public void errorShown(String message) { }
}
