"""
Example usage:

OPERATORS = {
    "MINUS": "minus",
    "EQ": "eq",
    "OR": "or",
    "AND": "and",
}

example = {
    "conditions": {
        "and": {
            "eval": [
                {
                    "eq": {
                        "eval": "Payments.invoice.is_active",
                        "value": "Approved",
                    }
                },
                {
                    "eq": {
                        "eval": "Payments.invoice.status",
                        "value": "Approved",
                    }
                },
            ],
            "then": [] # Executions here
        }
    }
}

"""


import operator

class AST:
    """
    A class for matching conditions in a dynamic field configuration.
    This class uses the Abstract Syntax Tree (AST) concept to evaluate
    complex logical and arithmetic expressions.
    """

    def __init__(self, operator, eval_expr, instance=None):
        """
        Initialize the AST with an operator and evaluation expression.

        :param operator: The operation to be performed (e.g., 'eq', 'and', 'or')
        :param eval_expr: The expression to be evaluated
        :param instance: Optional instance for ORM queries
        """
        # self.orm_query_handler = # add your db or any handler to get exp value
        # self.instance = # DB class instance or any Data class
        self.operator = operator
        self.eval_expr = eval_expr

        if isinstance(self.eval_expr.get("value", None), dict):
            _value = self._get_value(self.eval_expr["value"]["eval"])
            self.eval_expr["value"] = _value

    def evaluate(self):
        """
        Evaluates the condition based on the operator and expression.
        This method dynamically calls the appropriate evaluation method
        based on the operator.

        :return: The result of the evaluation
        """

        method_name = f"_{self.operator.lower()}"
        method = getattr(self, method_name, self._unknown)
        return method()

    def _eq(self):
        """
        Evaluates equality condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval)
        return value == self.eval_expr["value"], value

    def _in(self):
        """
        Evaluates in array condition.
        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval)
        return value in self.eval_expr["value"], value

    def _not(self):
        """
        Evaluates negation condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval)
        return value != self.eval_expr["value"], value

    def _and(self):
        """
        Evaluates logical AND condition.

        :return: Tuple (bool, 0) where bool indicates if both conditions are met
        """
        eval = self.eval_expr["eval"]
        left_result = self._subexpression(eval[0])
        right_result = self._subexpression(eval[1])
        return left_result and right_result, 0

    def _or(self):
        """
        Evaluates logical OR condition.

        :return: Tuple (bool, 0) where bool indicates if either condition is met
        """
        eval = self.eval_expr["eval"]
        left_result = self._subexpression(eval[0])
        if left_result:
            return True, 0
        right_result = self._subexpression(eval[1])
        return right_result, 0

    def _minus(self):
        """
        Evaluates subtraction operation.

        :return: Tuple (True, result) where result is the difference
        """
        return self._arithmetic(operator.sub)

    def _add(self):
        """
        Evaluates addition operation.

        :return: Tuple (True, result) where result is the sum
        """
        return self._arithmetic(operator.add)

    def _gte(self):
        """
        Evaluates greater than or equal to condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0

        return value >= self.eval_expr["value"], value

    def _gt(self):
        """
        Evaluates greater than condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0
        return value > self.eval_expr["value"], value

    def _lte(self):
        """
        Evaluates less than or equal to condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0
        return value <= self.eval_expr["value"], value

    def _lt(self):
        """
        Evaluates less than condition.

        :return: Tuple (bool, value) where bool indicates if condition is met
        """
        eval = self.eval_expr["eval"]
        value = self._get_value(eval) or 0
        return value < self.eval_expr["value"], value

    def _unknown(self):
        """
        Handles unknown operators by raising an exception.

        :raises ValueError: If the operator is not recognized
        """
        raise ValueError(f"Unknown operator: {self.operator}")

    def _get_value(self, eval):
        """
        Retrieves the value from an evaluation expression.
        If the expression contains another operator, it recursively evaluates it.

        :param eval: The evaluation expression
        :return: The resulting value
        """
        pass

    def _subexpression(self, expr):
        """
        Evaluates a subexpression by creating a new AST instance.

        :param expr: The subexpression to evaluate
        :return: The result of the subexpression evaluation
        """
        # Get operator
        key = expr.get("operator", None)

        # Get value
        sub_ast = AST(self.session, key, expr, self.instance)
        sub_ast.orm_query_handler = self.orm_query_handler
        return sub_ast.evaluate()[0]

    def _arithmetic(self, op):
        """
        Performs arithmetic operations (addition or subtraction).

        :param op: The arithmetic operation function (e.g., operator.add, operator.sub)
        :return: Tuple (True, result) where result is the outcome of the arithmetic operation
        """
        eval = self.eval_expr["eval"]
        left = self.orm_query_handler.execute(eval[0]) or 0
        right = self.orm_query_handler.execute(eval[1]) or 0
        return True, op(left, right)